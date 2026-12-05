package main
import("encoding/json";"errors";"fmt";"net/http";"regexp";"strings";"strconv")
var groupIDPattern=regexp.MustCompile(`^-[0-9]{5,19}$`)
type NotifyRequest struct{Token string `json:"token"`; Chat string `json:"chat"`; ID string `json:"id"`; Source string `json:"source"`; Test bool `json:"test"`; Confirm bool `json:"confirm"`}
func validGroupID(s string)bool{n,e:=strconv.ParseInt(s,10,64);return e==nil&&n<0&&groupIDPattern.MatchString(s)}
func botNotify(base,token,chat,message string)(int64,error){
 if !botTokenPattern.MatchString(token)||!validGroupID(chat){return 0,errors.New("Проверьте токен бота и отрицательный числовой ID своей группы")}
 if strings.TrimSpace(message)==""||len([]rune(message))>4000{return 0,errors.New("Некорректный текст уведомления")}
 body,e:=json.Marshal(map[string]any{"chat_id":chat,"text":message,"link_preview_options":map[string]bool{"is_disabled":true}});if e!=nil{return 0,errors.New("Ошибка подготовки сообщения")}
 req,e:=http.NewRequest("POST",base+"/bot"+token+"/sendMessage",strings.NewReader(string(body)));if e!=nil{return 0,errors.New("Ошибка запроса Telegram")};req.Header.Set("Content-Type","application/json")
 r,e:=client.Do(req);if e!=nil{return 0,errors.New("Ответ Telegram не получен; проверьте группу перед повторной отправкой")};defer r.Body.Close()
 if r.StatusCode==429{return 0,errors.New("Telegram ограничил запросы; автоматический повтор отключён")}
 if r.StatusCode!=200{return 0,fmt.Errorf("Telegram HTTP %d — проверьте доступ бота к группе",r.StatusCode)}
 var v struct{OK bool `json:"ok"`;Result struct{ID int64 `json:"message_id"`} `json:"result"`}
 if e=decodeBoundedJSON(r.Body,1<<20,&v);e!=nil||!v.OK||v.Result.ID<=0{return 0,errors.New("Отправка не подтверждена; проверьте группу перед повтором")};return v.Result.ID,nil
}
func limitRunes(s string,n int)string{r:=[]rune(s);if len(r)<=n{return s};return string(r[:n])+"…"}
func notificationText(l Lead)string{return "Sales Flow · "+limitRunes(l.Category,120)+"\n\n"+limitRunes(l.Message,2200)+"\n\nЧерновик (не отправлен заказчику):\n"+limitRunes(l.Draft,900)+"\n\nИсточник: "+limitRunes(l.URL,450)}
func(a *App)handleNotify(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q NotifyRequest;if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil||!q.Confirm||!validGroupID(q.Chat)||!botTokenPattern.MatchString(q.Token){output(w,400,map[string]string{"error":"Подтвердите отправку в свою группу и проверьте токен и ID"});return}
 if !a.notifyMu.TryLock(){output(w,409,map[string]string{"error":"Уведомление уже отправляется"});return};defer a.notifyMu.Unlock();message:="Sales Flow: тестовое уведомление. Это не отклик заказчику."
 if !q.Test{a.mu.Lock();s,e:=load(a.path(true));a.mu.Unlock();if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return};found:=false;for _,l:=range s.Rows{if l.ID==q.ID&&l.Source==q.Source&&l.State=="draft"&&l.Draft!=""&&l.Source!="local-demo"&&l.Source!="shikari-demo"{message=notificationText(l);found=true;break}};if !found{output(w,400,map[string]string{"error":"Выберите рабочую заявку с черновиком"});return}}
 if q.Test{id,e:=botNotify("https://api.telegram.org",q.Token,q.Chat,message);if e!=nil{output(w,502,map[string]string{"error":e.Error()});return};output(w,200,map[string]any{"message_id":id});return};id,repeated,e:=deliverOnce(a.dir,q.Chat,q.Source,q.ID,func()(int64,error){return botNotify("https://api.telegram.org",q.Token,q.Chat,message)});if e!=nil{output(w,409,map[string]string{"error":e.Error()});return};output(w,200,map[string]any{"message_id":id,"already_sent":repeated})
}
