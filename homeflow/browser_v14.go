package main
import (
 "context"
 "encoding/json"
 "errors"
 "net/url"
 "strconv"
 "strings"
 "time"
)
type ytCandidate struct{
 Title string `json:"title"`
 URL string `json:"url"`
 Progress *int `json:"progress,omitempty"`
}
func publicYTCandidates(items []ytCandidate) []object{
 out:=[]object{}
 for _,v:=range items{
  if len(out)==8{break}
  if validYouTubeTarget(v.URL,false)||validYouTubeTarget(v.URL,true){out=append(out,object{"title":short(v.Title,180)})}
 }
 return out
}
const chromeNavigationScript=`on run argv
set operation to item 1 of argv
set requested to item 2 of argv
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set w to front window
 set n to count of tabs of w
 if n is 0 then return "no_window"
 if operation is "tab_list" then
  set names to {}
  repeat with i from 1 to n
   if i > 40 then exit repeat
   set tabTitle to title of tab i of w
   set end of names to ((i as text) & ". " & tabTitle & linefeed)
  end repeat
  return names as text
 end if
 if operation is "tab_focus" then
  set ix to requested as integer
  if ix < 1 or ix > n then return "invalid_index"
  set active tab index of w to ix
  activate
  if active tab index of w is ix then return "confirmed"
  return "unconfirmed"
 end if
 set t to active tab of w
 set currentURL to URL of t
 -- Never navigate away from or close Home Flow or another non-HTTPS/local tab.
 if currentURL does not start with "https://" then return "protected_tab"
 if currentURL starts with "https://localhost" or currentURL starts with "https://127." or currentURL starts with "https://[::1]" then return "protected_tab"
 if operation is "tab_close" then
  set oldID to id of t
  set oldWindowID to id of w
  close t
  if not (exists window id oldWindowID) then return "accepted"
  set w to window id oldWindowID
  repeat with otherTab in tabs of w
   if id of otherTab is oldID then return "unconfirmed"
  end repeat
  return "confirmed"
 else if operation is "back" then
  go back t
 else if operation is "forward" then
  go forward t
 else if operation is "reload" then
  reload t
 else
  return "unsupported"
 end if
 return "accepted"
end tell
end run`

const youtubePageActions=`(()=>{const a=ACTION,index=INDEX;const out=(status,extra={})=>JSON.stringify({status,...extra});
 if(!['www.youtube.com','youtube.com'].includes(location.hostname)||location.protocol!=='https:')return out('not_youtube');
 const page=location.href;
 const clean=s=>String(s||'').replace(/\s+/g,' ').trim().slice(0,180);
 const channel=location.pathname.match(/^\/(@[^/]+|channel\/[^/]+|c\/[^/]+|user\/[^/]+)(?:\/.*)?$/);
 if(a==='youtube_current'){
  const title=clean(document.querySelector?.('ytd-watch-metadata h1 yt-formatted-string,ytd-watch-metadata h1,#title h1')?.textContent||document.querySelector?.('yt-page-header-view-model h1,ytd-channel-name #text,#channel-header-container #channel-name')?.textContent||document.title?.replace(/\s*-\s*YouTube$/,''));
  return out('current',{title,page});
 }
 if(a==='youtube_channel_videos')return channel?out('matched',{url:location.origin+'/'+channel[1]+'/videos',page}):out('not_channel');
 const links=document.querySelectorAll('a#video-title[href],a#video-title-link[href],a.yt-lockup-metadata-view-model__title[href],h3 a[href^="/watch"],yt-lockup-metadata-view-model a[href^="/watch"]');
 const rows=[],seen=new Set();
 const progress=card=>{const el=card?.querySelector?.('ytd-thumbnail-overlay-resume-playback-renderer #progress,yt-thumbnail-overlay-progress-bar-view-model [role=progressbar],yt-thumbnail-overlay-progress-bar-view-model .ytThumbnailOverlayProgressBarHostWatchedProgressBar');if(!el)return null;const p=el.getAttribute?.('aria-valuenow')||el.style?.width||'';const m=String(p).match(/^([0-9]+(?:\.[0-9]+)?)%?$/);return m&&Number(m[1])>=0&&Number(m[1])<=100?Math.round(Number(m[1])):null;};
 const useful=s=>s&&!/^(?:\d{1,3}:){1,2}\d{2}$/.test(s)&&!/^(?:\d+\s*(?:мин(?:ут[аы]?)?|сек(?:унд[аы]?)?|час(?:а|ов)?|minutes?|seconds?|hours?)\s*)+$/i.test(s);
 for(const l of links){
  let u;try{u=new URL(l.href,location.href)}catch{continue}
  const id=u.searchParams.get('v');
  if(u.origin!==location.origin||u.pathname!=='/watch'||!/^[A-Za-z0-9_-]{11}$/.test(id||'')||seen.has(id))continue;
  const card=l.closest?.('ytd-rich-item-renderer,ytd-video-renderer,ytd-grid-video-renderer,yt-lockup-view-model,ytd-compact-video-renderer');
  if(card?.querySelector('ytd-ad-slot-renderer,ytd-promoted-sparkles-web-renderer'))continue;
  // Use heading and explicit title before accessibility label; thumbnail duration never counts.
  const heading=l.querySelector?.('yt-formatted-string,.yt-core-attributed-string')?.textContent;
  const title=[l.getAttribute('title'),heading,l.textContent,l.getAttribute('aria-label')].map(clean).find(useful);
  if(!title)continue;
  seen.add(id);rows.push({title,url:location.origin+'/watch?v='+id,progress:progress(card)});if(rows.length>=12)break;
 }
 // Modern YouTube can render metadata separately from thumbnail links.
 if(rows.length<12){
  const cards=document.querySelectorAll('yt-lockup-view-model,ytd-rich-grid-media,ytd-rich-item-renderer,ytd-video-renderer,ytd-grid-video-renderer');
  for(const card of cards){
   const heading=card.querySelector?.('h3 a,a#video-title-link,a#video-title,.yt-lockup-metadata-view-model__title');
   if(!heading)continue;
   const a=heading.matches?.('a[href]')?heading:(heading.closest?.('a[href]')||card.querySelector?.('a#thumbnail[href],a.yt-lockup-view-model__content-image[href]'));
   if(!a)continue;
   const title=[heading.getAttribute('title'),heading.textContent,heading.getAttribute('aria-label')].map(clean).find(useful);
   let u;try{u=new URL(a.href,location.href)}catch{continue}
   const id=u.searchParams.get('v');
   if(!title||u.origin!==location.origin||u.pathname!=='/watch'||!/^[A-Za-z0-9_-]{11}$/.test(id||'')||seen.has(id))continue;
   seen.add(id);rows.push({title,url:location.origin+'/watch?v='+id,progress:progress(card)});if(rows.length>=12)break;
  }
 }
 if(a==='youtube_pick'){
  const r=rows[index-1];return r?out('matched',{...r,page}):out('invalid_index',{page});
 }
 return out(rows.length?'listed':'no_results',{results:rows,page});
})()`
func youtubePageJS(action string,index int)string{
 a,_:=json.Marshal(action)
 return strings.Replace(strings.Replace(youtubePageActions,"ACTION",string(a),1),"INDEX",strconv.Itoa(index),1)
}
func musicBrowserSearch(ctx context.Context,q string)object{
 q=strings.TrimSpace(q)
 if q==""||len([]rune(q))>300{return failure(errors.New("Укажи название или исполнителя"))}
 u:="https://music.yandex.ru/search?"+url.Values{"text":{q}}.Encode()
 if e:=openChromeURL(ctx,u);e!=nil{return failure(e)}
 return ok(object{"status":"search_opened","playback_confirmed":false,"note":"Открыт глобальный поиск Яндекс Музыки; воспроизведение не подтверждено"})
}
func browserV14(ctx context.Context,a map[string]string)object{
 action:=a["action"]
 switch action{
 case "music_search":return musicBrowserSearch(ctx,a["query"])
 case "tab_list","tab_focus","tab_close","back","forward","reload":
  if action=="tab_focus"{i,e:=strconv.Atoi(a["value"]);if e!=nil||i<1||i>40{return failure(errors.New("Укажи номер вкладки от 1 до 40"))}}
  s,e:=macScript(ctx,chromeNavigationScript,action,a["value"]);if e!=nil{return failure(e)}
  switch s{
  case "protected_tab":return failure(errors.New("Локальная или служебная вкладка защищена; Home Flow нельзя закрыть голосом"))
  case "no_window","invalid_index","unconfirmed","unsupported":return failure(errors.New("Действие с вкладкой не подтверждено"))
  case "confirmed","accepted":return ok(object{"status":s})
  }
  if action=="tab_list"{return ok(object{"status":"listed","tabs":short(s,2000)})}
  return failure(errors.New("Не удалось подтвердить команду"))
 case "scroll_down","scroll_up","page_top","page_bottom":
  return browserScroll(ctx,action)
 case "youtube_results","youtube_pick","youtube_channel_videos":
  i:=0
  if action=="youtube_pick"{var e error;i,e=strconv.Atoi(a["value"]);if e!=nil||i<1||i>12{return failure(errors.New("Укажи номер видео от 1 до 12"))}}
  r,e:=youtubeJS(ctx,youtubePageJS(action,i));if e!=nil{return failure(e)}
  switch r.Status{
  case "confirmed","accepted":return ok(object{"status":r.Status})
  case "listed":
   out:=[]object{};for j,v:=range r.Results{if validYouTubeTarget(v.URL,false){out=append(out,object{"index":j+1,"title":short(v.Title,180)})}}
   return ok(object{"status":"listed","results":out,"note":"Порядок текущей страницы; при выборе список проверяется заново"})
  case "matched":
   if action=="youtube_channel_videos"{
    base:=strings.TrimSuffix(r.URL,"/videos")
    if !validYouTubeTarget(base,true){return failure(errors.New("Не подтверждён адрес канала"))}
    if e=openChromeURL(ctx,r.URL);e!=nil{return failure(e)}
    return ok(object{"status":"opened","note":"Открыт раздел Видео; порядок зависит от YouTube"})
   }
   if action!="youtube_pick"||!validYouTubeTarget(r.URL,false){return failure(errors.New("Не подтверждён адрес видео"))}
   if e=openChromeURL(ctx,r.URL);e!=nil{return failure(e)}
   u,_:=url.Parse(r.URL)
   select{case <-ctx.Done():return ok(object{"status":"opened","playback_confirmed":false});case <-time.After(150*time.Millisecond):}
   p:=youtubePlayer(ctx,"video_play",u.Query().Get("v"))
   return ok(object{"status":"opened","title":short(r.Title,180),"playback_confirmed":p["ok"]==true})
  default:return failure(errors.New("Открой нужную страницу YouTube; действие или результаты пока не доступны"))
  }
 default:return failure(errors.New("Неизвестная команда браузера"))
 }
}

const chromeScrollScript=`on run argv
set fixedScript to item 1 of argv
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set t to active tab of front window
 set pageURL to URL of t
 if pageURL does not start with "https://" then return "protected_tab"
 return execute t javascript fixedScript
end tell
end run`
func browserScrollJS(action string)string{
 a,_:=json.Marshal(action)
 return `(()=>{const a=`+string(a)+`;
 if(location.protocol!=='https:'||['localhost','127.0.0.1','[::1]'].includes(location.hostname))return 'protected_tab';
 const e=document.scrollingElement||document.documentElement,before=e.scrollTop,limit=Math.max(0,e.scrollHeight-innerHeight);
 const target=a==='page_top'?0:a==='page_bottom'?limit:Math.max(0,Math.min(limit,before+(a==='scroll_down'?1:-1)*Math.round(innerHeight*.8)));
 e.scrollTo({top:target,behavior:'instant'});
 return Math.abs(e.scrollTop-target)<3?'confirmed':'accepted';
 })()`
}
func browserScroll(ctx context.Context,action string)object{
 s,e:=macScript(ctx,chromeScrollScript,browserScrollJS(action));if e!=nil{return failure(e)}
 if s=="confirmed"||s=="accepted"{return ok(object{"status":s})}
 return failure(errors.New("Прокрутка недоступна на этой странице"))
}

const chromeYoutubeShortcutScript=`on run argv
set fixedScript to item 1 of argv
set expectedKey to item 2 of argv
if expectedKey is not in {"k", "f"} then return "unsupported"
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set w to front window
 set t to active tab of w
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
 keystroke expectedKey
end tell
return "sent"
end run`
func youtubeShortcutJS(action,expectedVideo string)string{
 a,_:=json.Marshal(action);v,_:=json.Marshal(expectedVideo)
 return `(()=>{const a=`+string(a)+`,expected=`+string(v)+`;
 if(!['www.youtube.com','youtube.com'].includes(location.hostname)||location.protocol!=='https:'||location.pathname!=='/watch')return 'unsupported';
 if(expected&&new URLSearchParams(location.search).get('v')!==expected)return 'changed';
 const player=document.querySelector('#movie_player'),video=player?.querySelector('video.html5-main-video');
 if(!video||player.classList.contains('ad-showing'))return 'unsupported';
 const active=document.activeElement;
 if(active&&(active.matches?.('input,textarea,select,[contenteditable=true]')||active.isContentEditable))return 'focused_input';
 if(a==='video_play'||a==='video_pause'){
  if(video.paused!==(a==='video_play'))return 'already';
 }else if(a==='video_fullscreen'||a==='video_exit_fullscreen'){
  const full=Boolean(document.fullscreenElement||document.webkitFullscreenElement||player.classList.contains('ytp-fullscreen'));
  if(full===(a==='video_fullscreen'))return 'already';
 }else{return 'unsupported'}
 const surface=player.querySelector('.ytp-play-button')||player;
 surface.focus({preventScroll:true});
 if(!player.contains(document.activeElement)&&document.activeElement!==player)return 'unsupported';
 return 'ready';
 })()`
}
func nativeYoutubeShortcut(ctx context.Context,action,expected string)bool{
 k:="";switch action{case "video_play","video_pause":k="k";case "video_fullscreen","video_exit_fullscreen":k="f";default:return false}
 s,e:=macScript(ctx,chromeYoutubeShortcutScript,youtubeShortcutJS(action,expected),k)
 return e==nil&&(s=="sent"||s=="already")
}
