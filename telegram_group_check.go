package main

import (
 "encoding/json"
 "errors"
 "fmt"
 "net/http"
 "strings"
 "strconv"
)

type groupCheckRequest struct { Token string `json:"token"`; Chat string `json:"chat"` }
type groupCheckResult struct { Username string `json:"username,omitempty"`; Title string `json:"title"`; Status string `json:"status"`; CanSend bool `json:"can_send"` }

func telegramRead(base,token,method string,body any,dst any)error{
 data,e:=json.Marshal(body);if e!=nil{return errors.New("Ошибка подготовки запроса")}
 req,e:=http.NewRequest("POST",base+"/bot"+token+"/"+method,strings.NewReader(string(data)));if e!=nil{return errors.New("Ошибка запроса Telegram")}
 req.Header.Set("Content-Type","application/json")
 r,e:=client.Do(req);if e!=nil{return errors.New("Telegram недоступен; повторите проверку")}
 defer r.Body.Close()
 if r.StatusCode!=200{return fmt.Errorf("Telegram HTTP %d — проверьте токен, ID группы и доступ бота",r.StatusCode)}
 var v struct{OK bool `json:"ok"`;Result json.RawMessage `json:"result"`}
 if e=decodeBoundedJSON(r.Body,1<<20,&v);e!=nil||!v.OK||len(v.Result)==0{return errors.New("Telegram не подтвердил запрос")}
 if e=json.Unmarshal(v.Result,dst);e!=nil{return errors.New("Некорректный ответ Telegram")}
 return nil
}

func checkTelegramGroup(base,token,chat string)(groupCheckResult,error){
 var out groupCheckResult
 if !botTokenPattern.MatchString(token)||!validGroupID(chat){return out,errors.New("Введите токен бота и отрицательный ID своей группы")}
 var bot struct{ID int64 `json:"id"`;IsBot bool `json:"is_bot"`;Username string `json:"username"`}
 if e:=telegramRead(base,token,"getMe",map[string]any{},&bot);e!=nil{return out,e}
 if !bot.IsBot||bot.ID<=0{return out,errors.New("Telegram не подтвердил бота")}
 var g struct{ID int64 `json:"id"`;Title string `json:"title"`;Type string `json:"type"`;Permissions *struct{CanSend bool `json:"can_send_messages"`} `json:"permissions"`}
 if e:=telegramRead(base,token,"getChat",map[string]any{"chat_id":chat},&g);e!=nil{return out,e}
 want,_:=strconv.ParseInt(chat,10,64)
 if g.ID!=want||(g.Type!="group"&&g.Type!="supergroup"){return out,errors.New("Укажите группу, а не канал или личный чат")}
 var member struct{Status string `json:"status"`;User struct{ID int64 `json:"id"`} `json:"user"`;IsMember bool `json:"is_member"`;CanSend bool `json:"can_send_messages"`}
 if e:=telegramRead(base,token,"getChatMember",map[string]any{"chat_id":chat,"user_id":bot.ID},&member);e!=nil{return out,e}
 if member.User.ID!=bot.ID{return out,errors.New("Telegram вернул данные другого участника")}
 if username.MatchString(bot.Username){out.Username=bot.Username};out.Title=limitRunes(g.Title,120);out.Status=member.Status
 switch member.Status{
 case "creator","administrator":out.CanSend=true
 case "member":out.CanSend=g.Permissions!=nil&&g.Permissions.CanSend
 case "restricted":out.CanSend=member.IsMember&&member.CanSend
 case "left","kicked":out.CanSend=false
 default:return out,errors.New("Неизвестный статус бота в группе")
 }
 return out,nil
}

func(a *App)handleGroupCheck(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q groupCheckRequest
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil||!botTokenPattern.MatchString(q.Token)||!validGroupID(q.Chat){output(w,400,map[string]string{"error":"Введите корректный токен и ID группы"});return}
 if !a.notifyMu.TryLock(){output(w,409,map[string]string{"error":"Проверка или отправка уже выполняется"});return};defer a.notifyMu.Unlock()
 v,e:=checkTelegramGroup(a.telegramBase(),q.Token,q.Chat)
 if e!=nil{output(w,502,map[string]string{"error":e.Error()});return};output(w,200,v)
}
