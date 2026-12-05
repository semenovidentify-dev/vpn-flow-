package main

import (
 "net/http"
 "strconv"
 "sort"
 "strings"
)
type telegramGroupChoice struct{ID string `json:"id"`;Title string `json:"title"`}
type groupDiscoveryUpdate struct{
 Membership *struct{Chat struct{ID int64 `json:"id"`;Type string `json:"type"`;Title string `json:"title"`} `json:"chat"`;New struct{Status string `json:"status"`} `json:"new_chat_member"`} `json:"my_chat_member"`
 Message *struct{Chat struct{ID int64 `json:"id"`;Type string `json:"type"`;Title string `json:"title"`} `json:"chat"`;Text string `json:"text"`} `json:"message"`
}
func discoverGroups(updates []groupDiscoveryUpdate) []telegramGroupChoice {
 groups:=map[string]telegramGroupChoice{}
 for _,u:=range updates{
  if m:=u.Membership;m!=nil&&(m.Chat.Type=="group"||m.Chat.Type=="supergroup"){
   id:=strconv.FormatInt(m.Chat.ID,10)
   if !validGroupID(id){continue}
   switch m.New.Status{case "left","kicked":delete(groups,id);case "member","administrator","creator","restricted":groups[id]=telegramGroupChoice{id,limitRunes(m.Chat.Title,120)}}
  }
  if m:=u.Message;m!=nil&&(m.Chat.Type=="group"||m.Chat.Type=="supergroup")&&strings.HasPrefix(m.Text,"/start"){
   id:=strconv.FormatInt(m.Chat.ID,10);if validGroupID(id){groups[id]=telegramGroupChoice{id,limitRunes(m.Chat.Title,120)}}
  }
 }
 out:=make([]telegramGroupChoice,0,len(groups));for _,g:=range groups{out=append(out,g)}
 sort.Slice(out,func(i,j int)bool{if out[i].Title==out[j].Title{return out[i].ID<out[j].ID};return out[i].Title<out[j].Title})
 return out
}
func(a *App)handleGroupDiscovery(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q struct{Token string `json:"token"`;Confirm bool `json:"confirm"`}
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil||!q.Confirm||!botTokenPattern.MatchString(q.Token){output(w,400,map[string]string{"error":"Введите токен и подтвердите поиск своей группы"});return}
 if !a.notifyMu.TryLock(){output(w,409,map[string]string{"error":"Дождитесь завершения проверки Telegram"});return};defer a.notifyMu.Unlock()
 var webhook struct{URL string `json:"url"`}
 if e:=telegramRead(a.telegramBase(),q.Token,"getWebhookInfo",map[string]any{},&webhook);e!=nil{output(w,502,map[string]string{"error":e.Error()});return}
 if webhook.URL!=""{output(w,409,map[string]string{"error":"У бота настроен другой получатель сообщений. Вставь ссылку на сообщение в группе. Настройки бота не изменены."});return}
 var updates []groupDiscoveryUpdate
 // No offset, no allowed_updates change, no acknowledgement. Only group metadata returned.
 if e:=telegramRead(a.telegramBase(),q.Token,"getUpdates",map[string]any{"timeout":0,"limit":100},&updates);e!=nil{output(w,502,map[string]string{"error":e.Error()});return}
 output(w,200,map[string]any{"groups":discoverGroups(updates),"limited":len(updates)>=100})
}
