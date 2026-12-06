package main
import (
 "context"
 "encoding/json"
 "errors"
 "net/url"
 "os/exec"
 "strconv"
 "strings"
 "sync"
 "time"
)
const managedChromeScript=`on siteMatches(pageURL, prefixA, prefixB)
 if pageURL is missing value then return false
 return pageURL starts with prefixA or pageURL starts with prefixB
end siteMatches
on run argv
set targetURL to item 1 of argv
set previousID to item 2 of argv
set prefixA to item 3 of argv
set prefixB to item 4 of argv
set forceNew to item 5 of argv
tell application "Google Chrome"
 set chosenWindow to missing value
 set chosenIndex to 0
 if forceNew is "no" and previousID is not "" then
  repeat with w in windows
   repeat with i from 1 to count of tabs of w
    set t to tab i of w
    if (id of t as text) is previousID then
     if my siteMatches(URL of t, prefixA, prefixB) then
      set chosenWindow to contents of w
      set chosenIndex to i
     end if
     exit repeat
    end if
   end repeat
   if chosenIndex > 0 then exit repeat
  end repeat
 end if
 if chosenIndex is 0 and forceNew is "no" and (count of windows) > 0 then
  set w to front window
  set t to active tab of w
  if my siteMatches(URL of t, prefixA, prefixB) then
   set chosenWindow to w
   set chosenIndex to active tab index of w
  end if
 end if
 if chosenIndex is 0 then
  if (count of windows) is 0 then
   set chosenWindow to make new window
   set chosenIndex to active tab index of chosenWindow
  else
   set chosenWindow to front window
   make new tab at end of tabs of chosenWindow with properties {URL:targetURL}
   set chosenIndex to count of tabs of chosenWindow
  end if
 end if
 set t to tab chosenIndex of chosenWindow
 if URL of t is not targetURL then set URL of t to targetURL
 set active tab index of chosenWindow to chosenIndex
 try
  set index of chosenWindow to 1
 end try
 activate
 set selectedID to id of t as text
 if (id of active tab of front window as text) is not selectedID then return "unconfirmed"
 return selectedID
end tell
end run`
var managedTabs=struct{sync.Mutex; ids map[string]string}{ids:map[string]string{}}
func browserScope(raw string)(scope,prefixA,prefixB string,err error){
 safe,e:=safeBrowserURL(raw);if e!=nil{return "","","",e}
 u,_:=url.Parse(safe)
 host:=strings.ToLower(u.Host)
 if host=="www.youtube.com"||host=="youtube.com"{return "youtube","https://www.youtube.com/","https://youtube.com/",nil}
 prefix:="https://"+host+"/"
 return host,prefix,prefix,nil
}
func managedBrowserOpenMode(ctx context.Context,raw string,force bool)error{
 scope,a,b,e:=browserScope(raw);if e!=nil{return e}
 managedTabs.Lock();defer managedTabs.Unlock()
 mode:="no";if force{mode="yes"}
 id,e:=macScript(ctx,managedChromeScript,raw,managedTabs.ids[scope],a,b,mode)
 if e!=nil{
  // Preserve the old open-site behavior when Apple Events has explicitly been denied.
  // Never retry with a second tab on an ambiguous error after a possible mutation.
  if strings.Contains(e.Error(),"-1743") && ctx.Err()==nil{
   if er:=exec.CommandContext(ctx,"/usr/bin/open","-a","Google Chrome",raw).Run();er==nil{return nil}
  }
  return e
 }
 if n,e:=strconv.ParseInt(id,10,64);e!=nil||n<=0{return errors.New("Chrome не подтвердил рабочую вкладку; не создаю ещё одну")}
 managedTabs.ids[scope]=id
 return nil
}
func managedBrowserOpen(ctx context.Context,raw string)error{return managedBrowserOpenMode(ctx,raw,false)}
func newBrowserTab(ctx context.Context,raw string)object{
 u,e:=safeBrowserURL(raw);if e!=nil{return failure(e)}
 if e=managedBrowserOpenMode(ctx,u,true);e!=nil{return failure(e)}
 return ok(object{"status":"opened","note":"Открыта новая рабочая вкладка по явной просьбе"})
}
const fullscreenKeyboardScript=`on run argv
set fixedScript to item 1 of argv
set operation to item 2 of argv
if operation is not in {"video_fullscreen", "video_exit_fullscreen"} then return "unsupported"
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set t to active tab of front window
 set beforeID to id of t
 set beforeURL to URL of t
 if beforeURL does not start with "https://www.youtube.com/watch?" and beforeURL does not start with "https://youtube.com/watch?" then return "unsupported"
 activate
 delay 0.1
 if id of active tab of front window is not beforeID then return "changed"
 if URL of active tab of front window is not beforeURL then return "changed"
 set checked to execute t javascript fixedScript
 if checked is not "ready" then return checked
end tell
tell application "System Events"
 if not (exists application process "Google Chrome") then return "changed"
 if frontmost of application process "Google Chrome" is not true then return "changed"
 if operation is "video_fullscreen" then
  key code 49
 else
  key code 53
 end if
end tell
return "sent"
end run`
func fullscreenPreflightJS(action,expected string)string{
 a,_:=json.Marshal(action);v,_:=json.Marshal(expected)
 return `(()=>{const a=`+string(a)+`,expected=`+string(v)+`;
 if(!['www.youtube.com','youtube.com'].includes(location.hostname)||location.protocol!=='https:'||location.pathname!=='/watch')return 'unsupported';
 if(expected&&new URLSearchParams(location.search).get('v')!==expected)return 'changed';
 const player=document.querySelector('#movie_player'),video=player?.querySelector('video.html5-main-video');
 if(!video||player.classList?.contains('ad-showing'))return 'no_video';
 const want=a==='video_fullscreen',full=Boolean(document.fullscreenElement||document.webkitFullscreenElement);
 if(full===want)return 'already';
 if(!want)return 'ready';
 const active=document.activeElement;
 if(active&&(active.matches?.('input,textarea,select,[contenteditable=true]')||active.isContentEditable))return 'focused_input';
 const b=player.querySelector('.ytp-fullscreen-button');
 if(!b||b.disabled)return 'missing_button';
 b.focus({preventScroll:true});
 return document.activeElement===b&&(!document.hasFocus||document.hasFocus())?'ready':'focus_failed';
 })()`
}
func youtubeFullscreen(ctx context.Context,action,expected string)object{
 status,e:=macScript(ctx,fullscreenKeyboardScript,fullscreenPreflightJS(action,expected),action)
 if e!=nil{return failure(errors.New(e.Error()+". Проверь Универсальный доступ и Автоматизацию System Events для Home Flow"))}
 if status!="sent"&&status!="already"{
  return failure(errors.New("YouTube не подготовил кнопку полноэкранного режима ("+short(status,60)+"). Открой видео, выйди из поля поиска и повтори"))
 }
 deadline:=time.Now().Add(3*time.Second)
 for{
  r,e:=youtubeJS(ctx,youtubePlayerJS(action,false,expected));if e==nil&&r.Status=="confirmed"{return ok(object{"status":"confirmed","method":"native_fullscreen_key","action":action})}
  if time.Now().After(deadline)||ctx.Err()!=nil{break}
  select{case <-ctx.Done():return failure(errors.New("Полноэкранный режим не подтверждён"));case <-time.After(180*time.Millisecond):}
 }
 return failure(errors.New("Клавиша отправлена, но YouTube не подтвердил полноэкранный режим. Проверь, работает ли F при ручном клике на плеер, и разрешения Home Flow"))
}
