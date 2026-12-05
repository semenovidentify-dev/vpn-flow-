package main
import("net/http";"strings";"time";"unicode/utf8")
var manualProviders=map[string]bool{"lidopad":true,"orunt":true,"shikari":true,"pixel":true,"getclient":true,"leadscanner":true,"freelance-tg":true,"tghunter":true,"golubin":true,"openradar":true,"other":true}
type ManualLead struct{Provider string `json:"provider"`; Message string `json:"message"`; Link string `json:"link"`; Published string `json:"published"`}
func(a *App)handleManualLead(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q ManualLead;if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,128<<10),128<<10,&q);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return}
 q.Message=strings.TrimSpace(q.Message);q.Link=strings.TrimSpace(q.Link);q.Published=strings.TrimSpace(q.Published)
 if !manualProviders[q.Provider]||q.Message==""||!utf8.ValidString(q.Message)||len(q.Message)>100000{output(w,400,map[string]string{"error":"Выберите источник и вставьте текст заявки"});return}
 if q.Link!=""&&safeURL(q.Link)==""{output(w,400,map[string]string{"error":"Допустима только корректная HTTPS-ссылка"});return}
 if q.Published!=""{if _,ok:=recordTime(q.Published);!ok{output(w,400,map[string]string{"error":"Дата должна быть в ISO 8601 с часовым поясом"});return}}
 a.mu.Lock();defer a.mu.Unlock();p:=a.path(true);s,e:=load(p);if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return}
 start:=time.Now();source:="manual-"+q.Provider;beforeSeen,beforeRows:=len(s.Seen),len(s.Rows)
 records:=[]Record{{ID:key(q.Provider+"\n"+q.Link+"\n"+norm(q.Message)+"\n"+q.Published),Message:q.Message,Link:q.Link,Date:q.Published,Resource:"Ручной импорт"}}
 st:=s.ingest(records,source);processed:=time.Now();changed:=len(s.Seen)!=beforeSeen||len(s.Rows)!=beforeRows;if changed{if e=save(p,s);e!=nil{output(w,500,map[string]string{"error":"Ошибка записи базы"});return}}
 st.Timing=importTiming(source,records,start,start,processed,time.Now(),changed);output(w,200,st)
}
