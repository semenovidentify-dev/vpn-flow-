package main
import("errors";"fmt";"net/http";"net/url";"strconv";"strings";"time")
type IntakeChat struct{ID int64 `json:"id"`;Type string `json:"type"`;Username string `json:"username"`}
type IntakeUpdate struct{ID int64 `json:"update_id"`;Message *struct{Chat IntakeChat `json:"chat"`;Text string `json:"text"`;Caption string `json:"caption"`;Origin *struct{Type string `json:"type"`;Date int64 `json:"date"`;Chat IntakeChat `json:"chat"`;MessageID int64 `json:"message_id"`} `json:"forward_origin"`} `json:"message"`}
type IntakeRequest struct{Token string `json:"token"`;Chat string `json:"chat"`;Confirm bool `json:"confirm"`}
func fetchIntake(base,token string)([]IntakeUpdate,error){
 if !botTokenPattern.MatchString(token){return nil,errors.New("Некорректный токен бота")}
 // Read only: do not acknowledge or consume another application's queue.
 q:=url.Values{"timeout":{"0"},"limit":{"100"}}
 req,e:=http.NewRequest("POST",base+"/bot"+token+"/getUpdates",strings.NewReader(q.Encode()));if e!=nil{return nil,errors.New("Ошибка Telegram")}
 req.Header.Set("Content-Type","application/x-www-form-urlencoded")
 r,e:=client.Do(req);if e!=nil{return nil,errors.New("Telegram недоступен")};defer r.Body.Close()
 if r.StatusCode!=200{return nil,fmt.Errorf("Telegram HTTP %d — проверьте токен, webhook и отсутствие другого получателя",r.StatusCode)}
 var v struct{OK bool `json:"ok"`;Result []IntakeUpdate `json:"result"`}
 if e=decodeBoundedJSON(r.Body,4<<20,&v);e!=nil||!v.OK||v.Result==nil{return nil,errors.New("Некорректный ответ Telegram")}
 return v.Result,nil
}
func intakeRecords(updates []IntakeUpdate,chat int64,allowed map[string]bool)([]Record,int){
 out:=[]Record{};excluded:=0
 for _,u:=range updates{m:=u.Message;if m==nil||m.Chat.ID!=chat||m.Chat.Type!="private"||m.Origin==nil{excluded++;continue};o:=m.Origin;name:=strings.ToLower(o.Chat.Username)
 if o.Type!="channel"||o.Chat.Type!="channel"||o.Chat.ID>=0||o.MessageID<=0||o.Date<=0||!username.MatchString(name)||!allowed["https://t.me/"+name]{excluded++;continue}
 content:=strings.TrimSpace(m.Text);if content==""{content=strings.TrimSpace(m.Caption)};if content==""||len(content)>100000{excluded++;continue}
 out=append(out,Record{ID:strconv.FormatInt(o.Chat.ID,10)+":"+strconv.FormatInt(o.MessageID,10),Message:content,Link:"https://t.me/"+name+"/"+strconv.FormatInt(o.MessageID,10),Date:time.Unix(o.Date,0).UTC().Format(time.RFC3339),Resource:"Telegram"})
 };return out,excluded
}
func(a *App)handleIntake(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q IntakeRequest;if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil||!q.Confirm||!botTokenPattern.MatchString(q.Token){output(w,400,map[string]string{"error":"Подтвердите импорт из своего выделенного бота"});return}
 chat,e:=strconv.ParseInt(q.Chat,10,64);if e!=nil||chat<=0{output(w,400,map[string]string{"error":"Укажите числовой ID своего личного чата с ботом"});return}
 if !a.intakeMu.TryLock(){output(w,409,map[string]string{"error":"Импорт Telegram уже выполняется"});return};defer a.intakeMu.Unlock()
 a.mu.Lock();enabled,e:=providerEnabled(a.dir,"telegram");a.mu.Unlock();if e!=nil||!enabled{output(w,409,map[string]string{"error":"Telegram отключён или настройки недоступны"});return}
 started:=time.Now();updates,e:=fetchIntake("https://api.telegram.org",q.Token);if e!=nil{output(w,502,map[string]string{"error":e.Error()});return};fetched:=time.Now()
 a.mu.Lock();defer a.mu.Unlock();enabled,e=providerEnabled(a.dir,"telegram");if e!=nil||!enabled{output(w,409,map[string]string{"error":"Telegram отключён"});return}
 sources,e:=readSources(a.dir);if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы каналов"});return};allowed:=map[string]bool{};for _,s:=range sources{allowed[s.URL]=true}
 rows,excluded:=intakeRecords(updates,chat,allowed);p:=a.path(true);store,e:=load(p);if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return}
 beforeRows,beforeSeen:=len(store.Rows),len(store.Seen);st:=store.ingest(rows,"telegram-intake");processed:=time.Now();changed:=beforeRows!=len(store.Rows)||beforeSeen!=len(store.Seen)
 if changed{if e=save(p,store);e!=nil{output(w,500,map[string]string{"error":"Ошибка записи базы"});return}}
 st.ExcludedOrigin=excluded;st.Warning=fmt.Sprintf("Прочитано обновлений: %d; исключено: %d. Очередь не подтверждена и не очищена.",len(updates),excluded);if len(updates)==100{st.Warning+=" Достигнут предел 100: следующие обновления могут быть недоступны."};st.Timing=importTiming("telegram-intake",rows,started,fetched,processed,time.Now(),changed);output(w,200,st)
}
