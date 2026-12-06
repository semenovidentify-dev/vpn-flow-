package main

import (
 "context"
 "errors"
 "html"
 "os/exec"
 "runtime"
 "strconv"
 "strings"
 "time"
 "unicode/utf8"
)

const closeAppScript = `on run argv
set appName to item 1 of argv
tell application "System Events"
 if not (exists application process appName) then return "not_running"
end tell
try
 with timeout of 5 seconds
  tell application appName to quit
 end timeout
on error
 return "unconfirmed"
end try
tell application "System Events"
 repeat 8 times
  if not (exists application process appName) then return "closed"
  delay 0.25
 end repeat
end tell
return "unconfirmed"
end run`

const windowAppScript = `on run argv
set appName to item 1 of argv
set operation to item 2 of argv
tell application "System Events"
 if not (exists application process appName) then return "not_running"
 tell application process appName
  if (count of windows) is 0 then return "no_window"
  set targetWindow to window 1
  if operation is "restore" or operation is "focus" then
   if value of attribute "AXMinimized" of targetWindow is true then set value of attribute "AXMinimized" of targetWindow to false
   set frontmost to true
   try
    perform action "AXRaise" of targetWindow
   end try
   if value of attribute "AXMinimized" of targetWindow is false and frontmost is true then return "visible"
  else if operation is "close_window" then
   set beforeCount to count of windows
   set closeButton to value of attribute "AXCloseButton" of targetWindow
   if closeButton is missing value then return "unsupported"
   perform action "AXPress" of closeButton
   delay 0.4
   if (count of windows) < beforeCount then return "closed_window"
  else if operation is "fullscreen" or operation is "unfullscreen" then
   set desired to (operation is "fullscreen")
   if not (exists attribute "AXFullScreen" of targetWindow) then return "unsupported"
   set value of attribute "AXFullScreen" of targetWindow to desired
   delay 0.4
   if value of attribute "AXFullScreen" of targetWindow is desired then return "fullscreen_changed"
  end if
 end tell
end tell
return "unconfirmed"
end run`

const notesCreateScript = `on run argv
set noteTitle to item 1 of argv
set noteBody to item 2 of argv
tell application "Notes"
 set targetAccount to default account
 set targetFolder to default folder of targetAccount
 set newNote to make new note at targetFolder with properties {name:noteTitle, body:noteBody}
 set noteID to id of newNote
 if noteID is not missing value and noteID is not "" then return "created"
end tell
return "unconfirmed"
end run`

const chatReadScript = `on run argv
set appName to item 1 of argv
tell application "System Events"
 if not (exists application process appName) then return "not_running"
 tell application process appName
  if (count of windows) is 0 then return "no_window"
  set frontmost to true
  set controlsList to entire contents of front window
  set candidates to {}
  repeat with itemRef in controlsList
   set uiItem to contents of itemRef
   try
    if role of uiItem is "AXButton" or role of uiItem is "AXMenuItem" then
     set labels to {}
     try
      set end of labels to (name of uiItem as text)
     end try
     try
      set end of labels to (description of uiItem as text)
     end try
     try
      set end of labels to (help of uiItem as text)
     end try
     try
      set end of labels to (value of attribute "AXTitle" of uiItem as text)
     end try
     try
      set end of labels to (value of attribute "AXDescription" of uiItem as text)
     end try
     try
      set end of labels to (value of attribute "AXIdentifier" of uiItem as text)
     end try
     set found to false
     repeat with oneLabel in labels
      ignoring case
       if (oneLabel as text) contains "read aloud" or (oneLabel as text) contains "read-aloud" or (oneLabel as text) contains "read_aloud" or (oneLabel as text) contains "readaloud" or (oneLabel as text) contains "прочитать вслух" or (oneLabel as text) contains "читать вслух" or (oneLabel as text) is in {"Озвучить", "Озвучить ответ"} then
        if (oneLabel as text) does not contain "stop" and (oneLabel as text) does not contain "остановить" then set found to true
       end if
      end ignoring
     end repeat
     if found and enabled of uiItem is true then set end of candidates to uiItem
    end if
   end try
  end repeat
  if (count of candidates) is 0 then return "missing_button"
  -- Prefer the lowest visible matching control in this window; no arbitrary click.
  set targetButton to missing value
  set bestY to -100000
  try
   set winPosition to position of front window
   set winSize to size of front window
   set topY to item 2 of winPosition
   set bottomY to topY + (item 2 of winSize)
   repeat with candidateRef in candidates
    set candidate to contents of candidateRef
    try
     set candidatePosition to position of candidate
     set candidateY to item 2 of candidatePosition
     if candidateY >= topY and candidateY < bottomY and candidateY > bestY then
      set bestY to candidateY
      set targetButton to candidate
     end if
    end try
   end repeat
  end try
  if targetButton is missing value then
   if (count of candidates) is not 1 then return "ambiguous"
   set targetButton to item 1 of candidates
  end if
  perform action "AXPress" of targetButton
  return "press_accepted"
 end tell
end tell
end run`

func macScript(ctx context.Context,script string,args ...string)(string,error){
 if runtime.GOOS!="darwin" { return "",errors.New("Требуется macOS") }
 ctx,cancel:=context.WithTimeout(ctx,10*time.Second);defer cancel()
 b,e:=exec.CommandContext(ctx,"/usr/bin/osascript",append([]string{"-e",script},args...)...).CombinedOutput()
 if e!=nil {return "",macDiagnostic(ctx.Err(),string(b))}
 return strings.TrimSpace(string(b)),nil
}

func closeMac(ctx context.Context,name string) object {
 name=strings.ToLower(strings.TrimSpace(name))
 if name=="chrome"||name=="finder" {return failure(errors.New("Chrome содержит голосовую сессию, а Finder является системным приложением; их завершение отключено"))}
 apps:=macApps[name];if len(apps)==0{return failure(errors.New("Уточни приложение из разрешённого списка"))}
 for _,app:=range apps {
  status,e:=macScript(ctx,closeAppScript,app);if e!=nil{return failure(e)}
  switch status{case "not_running":continue;case "closed":return ok(object{"app":app,"status":"closed"});default:return failure(errors.New("Приложение не подтвердило завершение. Возможно, открыто окно сохранения; проверь его. Принудительно не закрываю"))}
 }
 return ok(object{"app":name,"status":"already_closed"})
}

func windowMac(ctx context.Context,name,action string) object {
 name=strings.ToLower(strings.TrimSpace(name))
 switch action{case "restore","focus","close_window","fullscreen","unfullscreen":default:return failure(errors.New("Неизвестное действие с окном"))}
 if name=="chrome"&&action=="close_window"{return failure(errors.New("Не закрываю окно Chrome: оно может содержать голосовую сессию"))}
 apps:=macApps[name];if len(apps)==0{return failure(errors.New("Уточни приложение из разрешённого списка"))}
 for _,app:=range apps {
  status,e:=macScript(ctx,windowAppScript,app,action);if e!=nil{return failure(e)}
  switch status{case "not_running","no_window":continue;case "visible","closed_window","fullscreen_changed":return ok(object{"app":app,"status":status});case "unsupported":return failure(errors.New("Окно не предоставляет это действие"));default:return failure(errors.New("Изменение окна не подтверждено; проверь возможный диалог сохранения"))}
 }
 return failure(errors.New("Открытое окно приложения не найдено"))
}

func noteHTML(title,text string) string {
 esc:=func(s string) string {return strings.ReplaceAll(html.EscapeString(s),"\n","<br>")}
 return "<div><b>"+esc(title)+"</b></div><div>"+esc(text)+"</div>"
}
func createAppleNote(ctx context.Context,title,text string) object {
 title=strings.TrimSpace(title);text=strings.TrimSpace(text)
 if title==""||text==""||utf8.RuneCountInString(title)>180||utf8.RuneCountInString(text)>3000{return failure(errors.New("Укажи название до 180 и текст до 3000 символов"))}
 status,e:=macScript(ctx,notesCreateScript,title,noteHTML(title,text));if e!=nil{return failure(e)}
 if status!="created"{return failure(errors.New("Создание заметки не подтверждено; не повторяй автоматически"))}
 return ok(object{"title":title,"status":"created"})
}

func isReadAloudLabel(s string)bool{
 l:=strings.ToLower(strings.TrimSpace(s))
 l=strings.NewReplacer("-"," ","_"," ").Replace(l)
 if strings.Contains(l,"stop")||strings.Contains(l,"останов")||strings.Contains(l,"прекрат"){return false}
 return strings.Contains(l,"read aloud")||strings.Contains(l,"readaloud")||l=="read response aloud"||strings.Contains(l,"прочитать вслух")||strings.Contains(l,"читать вслух")||strings.Contains(l,"прочесть вслух")||l=="озвучить"||l=="озвучить ответ"
}
func chatGPTRead(ctx context.Context) object {
 // Route the actual Chrome bundle before trying to traverse its AX tree.
 // The localized app name may be "Chrome", not "Google Chrome".
 if p:=nativeFrontmostPID();p>0&&nativeAppBundleID(p)=="com.google.Chrome"{return chatGPTWebRead(ctx)}
 app,pid,window,controls,e:=nativeAXInspectRead(ctx);if e!=nil{return failure(e)}
 if p,err:=strconv.ParseInt(pid,10,32);err==nil&&nativeAppBundleID(int32(p))=="com.google.Chrome"{return chatGPTWebRead(ctx)}
 if !strings.Contains(strings.ToLower(app),"chatgpt"){return failure(errors.New("Сейчас активно не окно ChatGPT. Открой нужный ответ и повтори"))}
 matches:=[]screenControl{}
 for _,c:=range controls{if (c.Role=="AXButton"||c.Role=="AXMenuItem")&&isReadAloudLabel(c.Label){matches=append(matches,c)}}
 if len(matches)==0{return failure(errors.New("Нативный AX-доступ работает, но кнопка озвучивания не найдена среди доступных элементов ChatGPT. Это не ошибка разрешения. Попробуй открыть меню ответа или воспользоваться анализом экрана."))}
 if len(matches)!=1{return failure(errors.New("Несколько доступных кнопок озвучивания; уточни ответ через Screen Intelligence"))}
 status,e:=nativeAXPress(ctx,app,pid,window,matches[0].Role,matches[0].Label);if e!=nil{return failure(e)}
 if status!="press_accepted"{return failure(errors.New("Нажатие не подтверждено"))}
 return ok(object{"status":"button_pressed","note":"Нативный AXPress принят; звук не проверен"})
}
