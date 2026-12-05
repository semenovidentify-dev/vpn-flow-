package main

import (
 "encoding/json"
 "errors"
 "net/http"
 "strings"
)

type savedConnection struct {
 Token string `json:"token"`
 Chat string `json:"chat"`
}
type connectionVault interface {
 Load(string) ([]byte,error)
 Save(string,[]byte) error
 Delete(string) error
}
var errNoConnection=errors.New("Нет сохранённого подключения")
func(a *App) vault() connectionVault {if a.connectionTestVault!=nil{return a.connectionTestVault};return systemVault{}}
func(a *App) handleConnection(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q struct{Action string `json:"action"`;Token string `json:"token"`;Chat string `json:"chat"`}
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return}
 if !a.connectionMu.TryLock(){output(w,409,map[string]string{"error":"Настройка подключения уже выполняется"});return};defer a.connectionMu.Unlock()
 if a.monitorSnapshot().Running{output(w,409,map[string]string{"error":"Сначала останови поиск"});return}
 vault:=a.vault(); account:=key(a.dir)
 if q.Action=="forget"{if e:=vault.Delete(account);e!=nil{output(w,500,map[string]string{"error":"Не удалось удалить подключение из Связки ключей"});return};output(w,200,map[string]bool{"ok":true});return}
 var c savedConnection
 switch q.Action{
 case "save":c=savedConnection{strings.TrimSpace(q.Token),strings.TrimSpace(q.Chat)}
 case "restore":
  b,e:=vault.Load(account);if errors.Is(e,errNoConnection){output(w,404,map[string]string{"error":"Нет сохранённого подключения"});return};if e!=nil||json.Unmarshal(b,&c)!=nil{output(w,500,map[string]string{"error":"Не удалось прочитать подключение из Связки ключей"});return}
 default:output(w,400,map[string]string{"error":"Неизвестное действие"});return
 }
 if !botTokenPattern.MatchString(c.Token)||!validGroupID(c.Chat){output(w,400,map[string]string{"error":"Некорректное подключение"});return}
 if !a.notifyMu.TryLock(){output(w,409,map[string]string{"error":"Telegram занят. Повтори позже."});return};defer a.notifyMu.Unlock()
 name,e:=verifyTelegramBot(a.telegramBase(),c.Token);if e!=nil{output(w,400,map[string]string{"error":e.Error()});return}
 g,e:=checkTelegramGroup(a.telegramBase(),c.Token,c.Chat);if e!=nil{output(w,400,map[string]string{"error":e.Error()});return};if !g.CanSend{output(w,400,map[string]string{"error":"Бот не может отправлять сообщения в группу"});return}
 if q.Action=="save"{b,e:=json.Marshal(c);if e!=nil||vault.Save(account,b)!=nil{output(w,500,map[string]string{"error":"Не удалось сохранить подключение в Связке ключей"});return};output(w,200,map[string]bool{"ok":true});return}
 // Explicit local restore only; authenticated loopback, no-store response, never log credentials.
 output(w,200,map[string]string{"token":c.Token,"chat":c.Chat,"username":name,"title":g.Title})
}
