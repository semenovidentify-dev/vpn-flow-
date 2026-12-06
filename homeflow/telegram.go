package main
import (
 "context"
 "errors"
 "net/url"
 "os/exec"
 "regexp"
 "runtime"
 "strings"
 "unicode"
 "unicode/utf8"
)
var telegramHandle=regexp.MustCompile(`^@[A-Za-z][A-Za-z0-9_]{3,31}$`)
func validTelegramText(s string,max int)bool{
 if strings.TrimSpace(s)==""||!utf8.ValidString(s)||utf8.RuneCountInString(s)>max{return false}
 for _,r:=range s{if unicode.IsControl(r)&&r!='\n'{return false}}
 return true
}
func telegramLink(handle string)(string,error){
 handle=strings.TrimSpace(handle)
 // Accept only explicit public t.me profile/channel links, never invite,
 // message, bot start, payment or other parameter-bearing deep links.
 if strings.HasPrefix(handle,"https://t.me/"){
  handle="@"+strings.TrimPrefix(handle,"https://t.me/")
 }
 if !telegramHandle.MatchString(handle){return "",errors.New("Нужен точный @username")}
 u:=url.URL{Scheme:"tg",Host:"resolve",RawQuery:url.Values{"domain":{handle[1:]}}.Encode()}
 return u.String(),nil
}
// Search only via a uniquely identified editable search field in a single running Telegram client.
// No clicks on search results, no account selection, no Enter.
const telegramSearchScript=`on run argv
set queryText to item 1 of argv
tell application "System Events"
 set matchesApps to every application process whose name is "Telegram" or name is "Telegram Desktop"
 if (count of matchesApps) is not 1 then return "client_ambiguous"
 set targetProc to item 1 of matchesApps
 tell targetProc
  if (count of windows) is 0 then return "no_window"
  set frontmost to true
  set itemsList to entire contents of front window
  set candidates to {}
  repeat with refItem in itemsList
   set el to contents of refItem
   try
    if role of el is in {"AXTextField", "AXSearchField"} then
     set labelText to ""
     try
      set labelText to labelText & " " & (description of el as text)
     end try
     try
      set labelText to labelText & " " & (value of attribute "AXPlaceholderValue" of el as text)
     end try
     try
      set labelText to labelText & " " & (value of attribute "AXSubrole" of el as text)
     end try
     ignoring case
      if labelText contains "search" or labelText contains "поиск" or labelText contains "найти" then
       if enabled of el is true then set end of candidates to el
      end if
     end ignoring
    end if
   end try
  end repeat
  if (count of candidates) is not 1 then return "search_field_unverified"
  set el to item 1 of candidates
  set value of attribute "AXFocused" of el to true
  if value of attribute "AXFocused" of el is not true then return "focus_failed"
  set value of attribute "AXValue" of el to queryText
  if (value of attribute "AXValue" of el as text) is queryText then return "search_entered"
 end tell
end tell
return "unconfirmed"
end run`
// Draft only when the exact chat title is exposed as the window title,
// and the composer is a unique empty editable control with an explicit label.
// Do not guess from a matching name somewhere in the sidebar.
const telegramDraftScript=`on run argv
set expectedTitle to item 1 of argv
set draftText to item 2 of argv
tell application "System Events"
 set matchesApps to every application process whose name is "Telegram" or name is "Telegram Desktop"
 if (count of matchesApps) is not 1 then return "client_ambiguous"
 set targetProc to item 1 of matchesApps
 tell targetProc
  if (count of windows) is 0 then return "no_window"
  set frontmost to true
  set w to front window
  if (name of w as text) is not expectedTitle then return "chat_unverified"
  set candidates to {}
  repeat with refItem in entire contents of w
   set el to contents of refItem
   try
    if role of el is in {"AXTextArea", "AXTextField"} then
     set labelText to ""
     try
      set labelText to value of attribute "AXPlaceholderValue" of el as text
     end try
     if labelText is "" or labelText is "missing value" then
      try
       set labelText to description of el as text
      end try
     end if
     ignoring case
      if labelText is in {"Message", "Write a message", "Сообщение", "Написать сообщение", "Введите сообщение"} then
       if enabled of el is true then set end of candidates to el
      end if
     end ignoring
    end if
   end try
  end repeat
  if (count of candidates) is not 1 then return "composer_unverified"
  set el to item 1 of candidates
  set oldText to value of attribute "AXValue" of el
  if oldText is not missing value and oldText is not "" then return "existing_draft"
  if (name of front window as text) is not expectedTitle then return "chat_changed"
  set value of attribute "AXFocused" of el to true
  if value of attribute "AXFocused" of el is not true then return "focus_failed"
  if (name of front window as text) is not expectedTitle then return "chat_changed"
  set oldText to value of attribute "AXValue" of el
  if oldText is not missing value and oldText is not "" then return "existing_draft"
  set value of attribute "AXValue" of el to draftText
  if (value of attribute "AXValue" of el as text) is draftText then return "draft_entered"
 end tell
end tell
return "unconfirmed"
end run`
// Explicit fallback for the user's manually selected, already focused composer.
 // No chat lookup, no focus stealing, no keystrokes, no send, no draft overwrite.
const telegramFocusedDraftScript=`on run argv
set draftText to item 1 of argv
tell application "System Events"
 set matchesApps to every application process whose name is "Telegram" or name is "Telegram Desktop"
 if (count of matchesApps) is not 1 then return "client_ambiguous"
 set targetProc to item 1 of matchesApps
 tell targetProc
  if frontmost is not true then return "telegram_not_active"
  if (count of windows) is 0 then return "no_window"
  set w to front window
  set windowTitle to name of w as text
  try
   set el to value of attribute "AXFocusedUIElement"
   set r to role of el
   if r is not in {"AXTextArea", "AXTextField"} then return "composer_unverified"
   if enabled of el is not true then return "composer_unverified"
   if value of attribute "AXFocused" of el is not true then return "focus_failed"
   set labelText to ""
   try
    set labelText to value of attribute "AXPlaceholderValue" of el as text
   end try
   if labelText is "" or labelText is "missing value" then
    try
     set labelText to description of el as text
    end try
   end if
   ignoring case
    if labelText is not in {"Message", "Write a message", "Write a message...", "Write a message…", "Сообщение", "Написать сообщение", "Написать сообщение…", "Введите сообщение"} then return "composer_unverified"
   end ignoring
   set oldText to value of attribute "AXValue" of el
   if oldText is not missing value and oldText is not "" then return "existing_draft"
   if frontmost is not true or (name of front window as text) is not windowTitle then return "chat_changed"
   if (value of attribute "AXFocusedUIElement") is not el then return "focus_failed"
   if value of attribute "AXFocused" of el is not true then return "focus_failed"
   set oldText to value of attribute "AXValue" of el
   if oldText is not missing value and oldText is not "" then return "existing_draft"
   set value of attribute "AXValue" of el to draftText
   if (value of attribute "AXValue" of el as text) is draftText then return "draft_entered"
  on error
   return "composer_unverified"
  end try
 end tell
end tell
return "unconfirmed"
end run`

func telegramCommand(ctx context.Context,a map[string]string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 switch a["action"]{
 case "open_handle":
  link,e:=telegramLink(a["query"]);if e!=nil{return failure(e)}
  if e=exec.CommandContext(ctx,"/usr/bin/open",link).Run();e!=nil{return failure(errors.New("Telegram не принял ссылку"))}
  return ok(object{"status":"open_requested","note":"Telegram принял ссылку на указанный @username; проверь открытый чат"})
 case "search":
  q:=strings.TrimSpace(a["query"]);if !validTelegramText(q,120)||strings.Contains(q,"\n"){return failure(errors.New("Укажи имя или название чата"))}
  r:=launchMac(ctx,"telegram",openMac);if r["ok"]!=true{return r}
  status,e:=macScript(ctx,telegramSearchScript,q);if e!=nil{return failure(e)}
  if status=="search_entered"{return ok(object{"status":"search_entered","note":"Имя введено в поле поиска Telegram. Выбери нужный чат; совпадение получателя ещё не подтверждено."})}
  return failure(errors.New("Поиск Telegram не подтверждён ("+short(status,60)+"). Нужна проверка интерфейса клиента; не выбираю случайный чат."))
 case "draft_focused":
  if !validTelegramText(a["text"],3000){return failure(errors.New("Нужен текст черновика"))}
  status,e:=macScript(ctx,telegramFocusedDraftScript,a["text"]);if e!=nil{return failure(e)}
  if status=="draft_entered"{return ok(object{"status":"draft_entered","note":"Текст введён в выбранное тобой поле сообщения. Ничего не отправлено. Проверь чат и текст."})}
  return failure(errors.New("Поле открытого чата не подтверждено ("+short(status,60)+"). Ничего не отправлено; не повторяю автоматически."))
 case "draft":
  title:=strings.TrimSpace(a["target"]);text:=a["text"]
  if !validTelegramText(title,160)||strings.Contains(title,"\n")||!validTelegramText(text,3000){return failure(errors.New("Укажи точное название открытого чата и текст"))}
  switch strings.ToLower(title){case "telegram","telegram desktop","телеграм":return failure(errors.New("Нужен конкретный чат"))}
  status,e:=macScript(ctx,telegramDraftScript,title,text);if e!=nil{return failure(e)}
  if status=="draft_entered"{return ok(object{"status":"draft_entered","note":"Черновик введён, сообщение не отправлено. Проверь получателя и активный аккаунт, затем отправь вручную."})}
  return failure(errors.New("Черновик не подтверждён ("+short(status,60)+"). Сам выбери нужный чат и поставь курсор в пустое поле сообщения. Затем явно попроси ввести текст в открытый чат. Ничего не отправлено."))
 default:return failure(errors.New("Поддерживаются поиск, открытие по @username и проверяемый черновик. Отправка и переключение аккаунтов пока вручную."))
 }
}
