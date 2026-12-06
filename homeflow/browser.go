package main

import (
 "context"
 "encoding/json"
 "errors"
 "net"
 "net/url"
 "os/exec"
 "regexp"
 "runtime"
 "strings"
 "time"
 "unicode"
 "unicode/utf8"
)

var browserSites=map[string]string{
 "youtube":"https://www.youtube.com/",
 "music":"https://music.yandex.ru/",
 "google":"https://www.google.com/",
 "yandex":"https://yandex.ru/",
 "chatgpt":"https://chatgpt.com/",
}
var dnsName=regexp.MustCompile(`^[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?$`)
func safeBrowserURL(raw string)(string,error){
 raw=strings.TrimSpace(raw)
 if len(raw)>2048||strings.ContainsAny(raw,"\\\r\n\t"){return "",errors.New("Недопустимый адрес")}
 u,e:=url.Parse(raw)
 if e!=nil||u.Scheme!="https"||u.User!=nil||u.Opaque!=""||u.Hostname()==""||(u.Port()!=""&&u.Port()!="443"){return "",errors.New("Нужен обычный HTTPS-адрес публичного сайта")}
 host:=strings.ToLower(strings.TrimSuffix(u.Hostname(),"."))
 if !dnsName.MatchString(host)||!strings.Contains(host,".")||net.ParseIP(host)!=nil||strings.HasSuffix(host,".local")||strings.HasSuffix(host,".localhost")||strings.HasSuffix(host,".internal")||strings.HasSuffix(host,".home")||strings.HasSuffix(host,".lan")||strings.HasSuffix(host,".test")||strings.HasSuffix(host,".invalid"){return "",errors.New("Локальные адреса и IP не поддерживаются")}
 for _,label:=range strings.Split(host,"."){if len(label)==0||len(label)>63||strings.HasPrefix(label,"-")||strings.HasSuffix(label,"-"){return "",errors.New("Некорректное имя сайта")}}
 tld:=host[strings.LastIndex(host,".")+1:]
 if !regexp.MustCompile(`^(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$`).MatchString(tld){return "",errors.New("Некорректный публичный адрес")}
 return u.String(),nil
}
func browserSearchURL(action,q string)(string,error){
 q=strings.TrimSpace(q)
 if q==""||utf8.RuneCountInString(q)>300{return "",errors.New("Укажи запрос от 1 до 300 символов")}
 if strings.IndexFunc(q,unicode.IsControl)>=0{return "",errors.New("Недопустимый поисковый запрос")}
 if action=="search"{return "https://www.google.com/search?"+url.Values{"q":{q}}.Encode(),nil}
 if action=="youtube_search"||action=="youtube_channel"||action=="youtube_play"{return "https://www.youtube.com/results?"+url.Values{"search_query":{q}}.Encode(),nil}
 return "",errors.New("Неизвестный поиск")
}
func openChromeURL(ctx context.Context,raw string)error{
 u,e:=safeBrowserURL(raw);if e!=nil{return e}
 if runtime.GOOS!="darwin"{return errors.New("Требуется macOS")}
 if e=exec.CommandContext(ctx,"/usr/bin/open","-a","Google Chrome",u).Run();e!=nil{return errors.New("Chrome не принял адрес")}
 return nil
}
const chromeTabScript=`on run argv
set operation to item 1 of argv
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set w to front window
 set n to count of tabs of w
 if n is 0 then return "no_tab"
 set currentIndex to active tab index of w
 if operation is "tab_next" then
  set targetIndex to (currentIndex mod n) + 1
 else
  set targetIndex to ((currentIndex + n - 2) mod n) + 1
 end if
 set active tab index of w to targetIndex
 activate
 if active tab index of w is targetIndex then return "switched"
end tell
return "unconfirmed"
end run`

const youtubeJSScript=`on run argv
set fixedScript to item 1 of argv
tell application "Google Chrome"
 if (count of windows) is 0 then return "{\"status\":\"no_window\"}"
 set t to active tab of front window
 set pageURL to URL of t
 if pageURL does not start with "https://www.youtube.com/" and pageURL does not start with "https://youtube.com/" then return "{\"status\":\"not_youtube\"}"
 return execute t javascript fixedScript
end tell
end run`

type ytResult struct{
 Status string `json:"status"`
 URL string `json:"url"`
 Title string `json:"title"`
 Results []ytCandidate `json:"results"`
 Page string `json:"page"`
}
func youtubeJS(ctx context.Context,code string)(ytResult,error){
 var r ytResult
 status,e:=macScript(ctx,youtubeJSScript,code)
 if e!=nil{return r,errors.New(e.Error()+". Для YouTube также проверь Chrome: Вид → Разработчик → Разрешить JavaScript из событий Apple")}
 if json.Unmarshal([]byte(status),&r)!=nil{return r,errors.New("YouTube не подтвердил действие")}
 return r,nil
}

// The query is encoded as JSON data, never inserted as executable source.
// Fixed selectors operate only on the active official YouTube search page.
func youtubeSelectionJS(q string,channel bool)string{
 qJSON,_:=json.Marshal(strings.TrimSpace(q))
 c:="false";if channel{c="true"}
 return `(()=>{const q=`+string(qJSON)+`,channel=`+c+`;
 const out=(status,url='',title='')=>JSON.stringify({status,url,title});
 if(!['www.youtube.com','youtube.com'].includes(location.hostname)||location.protocol!=='https:'||location.pathname!='/results'||new URLSearchParams(location.search).get('search_query')!==q)return out('wrong_page');
 const normalize=s=>String(s||'').normalize('NFKC').toLowerCase().replace(/ё/g,'е').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 const wanted=normalize(q);if(!wanted)return out('missing');
 const rows=channel?document.querySelectorAll('ytd-channel-renderer'):document.querySelectorAll('ytd-video-renderer,yt-lockup-view-model');
 const matches=new Map(),partial=new Map(),all=new Map();
 for(const row of rows){
  const a=channel?row.querySelector('a#main-link[href],a#channel-title[href],a[href^="/@"],a[href^="/channel/"]'):row.querySelector('a#video-title[href],a#video-title-link[href],a.yt-lockup-metadata-view-model__title[href]');
  if(!a)continue;
  const title=channel?(row.querySelector('#channel-title #text,#channel-title,yt-formatted-string#text')?.textContent||a.textContent):(a.getAttribute('title')||a.textContent);
  const u=new URL(a.href,location.href);
  if(u.origin!==location.origin)continue;
  if(channel?(!/^\/(?:@[^/]+|channel\/[^/]+|c\/[^/]+|user\/[^/]+)\/?$/.test(u.pathname)):(u.pathname!=='/watch'||!u.searchParams.get('v')))continue;
  const key=channel?u.pathname:u.searchParams.get('v'),candidate={url:channel?u.origin+u.pathname:u.origin+'/watch?v='+encodeURIComponent(key),title:String(title).trim().slice(0,200)};
  all.set(key,candidate);
  const titleNorm=normalize(title),handle=normalize(u.pathname.replace(/^\/@/,''));
  if(titleNorm===wanted||(channel&&handle===wanted))matches.set(key,candidate);
  else if(wanted.split(' ').every(w=>titleNorm.split(' ').includes(w)))partial.set(key,candidate);
 }
 if(matches.size===1){const x=matches.values().next().value;return out('matched',x.url,x.title);}
 if(matches.size===0&&partial.size===1){const x=partial.values().next().value;return out('matched',x.url,x.title);}
 if(matches.size>1||partial.size>1)return JSON.stringify({status:'ambiguous',page:location.href,results:[...(matches.size?matches:partial).values()].slice(0,8)});
 return JSON.stringify({status:rows.length?'no_exact_match':'loading',page:location.href,results:[...all.values()].slice(0,8)});
 })()`
}
func validYouTubeTarget(raw string,channel bool)bool{
 u,e:=url.Parse(raw);if e!=nil||u.Scheme!="https"||u.User!=nil||u.Port()!=""||(u.Host!="www.youtube.com"&&u.Host!="youtube.com"){return false}
 if channel{return regexp.MustCompile(`^/(?:@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)/?$`).MatchString(u.Path)&&u.RawQuery==""&&u.Fragment==""}
 return u.Path=="/watch"&&regexp.MustCompile(`^[A-Za-z0-9_-]{11}$`).MatchString(u.Query().Get("v"))&&len(u.Query())==1&&u.Fragment==""
}

func youtubeSelect(ctx context.Context,q string,channel bool) object {
 action:="youtube_play";if channel{action="youtube_channel"}
 u,e:=browserSearchURL(action,q);if e!=nil{return failure(e)}
 if e=openChromeURL(ctx,u);e!=nil{return failure(e)}
 deadline:=time.Now().Add(5*time.Second)
 code:=youtubeSelectionJS(q,channel)
 for time.Now().Before(deadline){
  select{case <-ctx.Done():return failure(errors.New("Поиск открыт, выбор не подтверждён"));case <-time.After(220*time.Millisecond):}
  r,e:=youtubeJS(ctx,code);if e!=nil{return object{"ok":false,"error":e.Error(),"search_opened":true}}
  switch r.Status{
  case "matched":
   if !validYouTubeTarget(r.URL,channel){return failure(errors.New("Небезопасный адрес результата"))}
   if e=openChromeURL(ctx,r.URL);e!=nil{return failure(e)}
   return ok(object{"status":"opened","title":short(r.Title,200),"url":r.URL,"note":"Chrome принял адрес; воспроизведение ещё не подтверждено"})
  case "ambiguous":if !channel&&isYouTubePage(r.Page){recentYouTube.save(r.Page,r.Results)};return object{"ok":false,"error":"Есть несколько подходящих результатов; предложи варианты или выбери по явной просьбе пользователя","search_opened":true,"results":publicYTCandidates(r.Results)}
  case "no_exact_match":if len(r.Results)>0{if !channel&&isYouTubePage(r.Page){recentYouTube.save(r.Page,r.Results)};return object{"ok":false,"error":"Точного или однозначного частичного совпадения нет; предложи варианты","search_opened":true,"results":publicYTCandidates(r.Results)}}
  case "loading","wrong_page","not_youtube","no_window":continue
  default:return object{"ok":false,"error":"Результаты открыты, точное совпадение не подтверждено","search_opened":true}
  }
 }
 return object{"ok":false,"error":"Результаты открыты, точное совпадение не найдено. Уточни название или выбери вручную","search_opened":true}
}
func youtubePlayerJS(action string,perform bool,expectedVideo string)string{
 a,_:=json.Marshal(action);expected,_:=json.Marshal(expectedVideo);p:="false";if perform{p="true"}
 return `(()=>{const a=`+string(a)+`,perform=`+p+`,expected=`+string(expected)+`;const out=status=>JSON.stringify({status});
 if(!['www.youtube.com','youtube.com'].includes(location.hostname)||location.protocol!=='https:'||location.pathname!=='/watch')return out('not_youtube');
 if(expected&&new URLSearchParams(location.search).get('v')!==expected)return out('wrong_video');
 const player=document.querySelector('#movie_player'),v=player?.querySelector('video.html5-main-video');if(!v)return out('no_video');if(player.classList?.contains('ad-showing'))return out('ad_playing');
 if(a==='video_play'||a==='video_pause'){
  const want=a==='video_play';if(v.paused!==want)return out('confirmed');
  if(perform){if(want){try{Promise.resolve(v.play()).catch(()=>{});}catch{}}else v.pause();}
  return out(v.paused!==want?'confirmed':'pending');
 }
 if(a==='video_fullscreen'||a==='video_exit_fullscreen'){
  const want=a==='video_fullscreen',isFull=()=>Boolean(document.fullscreenElement||document.webkitFullscreenElement||player.classList.contains('ytp-fullscreen'));
  if(isFull()===want)return out('confirmed');
  if(perform){const b=player.querySelector('.ytp-fullscreen-button');if(!b)return out('unsupported');b.click();}
  return out(isFull()===want?'confirmed':'pending');
 }
 return out('unsupported');
 })()`
}
func youtubePlayer(ctx context.Context,action,expectedVideo string)object{
 r,e:=youtubeJS(ctx,youtubePlayerJS(action,true,expectedVideo));if e!=nil{return failure(e)}
 for i:=0;i<6&&(r.Status=="pending"||(expectedVideo!=""&&(r.Status=="no_video"||r.Status=="wrong_video"||r.Status=="not_youtube")));i++{
  select{case <-ctx.Done():return failure(errors.New("Действие видео не подтверждено"));case <-time.After(200*time.Millisecond):}
  // Only issue the mutation after the expected video appears; once issued, only poll.
  perform:=expectedVideo!=""&&(r.Status=="no_video"||r.Status=="wrong_video"||r.Status=="not_youtube")
  r,e=youtubeJS(ctx,youtubePlayerJS(action,perform,expectedVideo));if e!=nil{return failure(e)}
 }
 if r.Status=="confirmed"{return ok(object{"status":"confirmed","action":action})}
 if (r.Status=="pending"||r.Status=="unsupported")&&ctx.Err()==nil{
  // Chrome may require a genuine input gesture. Try one guarded native shortcut,
  // then observe the result; never send blind keyboard toggles.
  if nativeYoutubeShortcut(ctx,action,expectedVideo){
   for i:=0;i<5;i++{
    select{case <-ctx.Done():return failure(errors.New("Команда отправлена, состояние видео не подтверждено"));case <-time.After(250*time.Millisecond):}
    check,e:=youtubeJS(ctx,youtubePlayerJS(action,false,expectedVideo))
    if e!=nil{break}
    if check.Status=="confirmed"{return ok(object{"status":"confirmed","action":action,"method":"native_shortcut"})}
    if check.Status!="pending"{break}
   }
  }
 }
 if r.Status=="not_youtube"||r.Status=="no_video"||r.Status=="no_window"{return failure(errors.New("Открой видео на активной вкладке YouTube"))}
 return failure(errors.New("YouTube не подтвердил действие; браузер может требовать ручной клик"))
}
func browserCommand(ctx context.Context,a map[string]string)object{
 action:=a["action"]
 var target string
 var e error
 switch action{
 case "site":target=browserSites[strings.ToLower(strings.TrimSpace(a["value"]))];if target==""{return failure(errors.New("Неизвестный сайт; укажи HTTPS-адрес"))}
 case "open_url":target,e=safeBrowserURL(a["url"])
 case "search","youtube_search":target,e=browserSearchURL(action,a["query"])
 case "youtube_channel","youtube_play":
  r:=youtubeSelect(ctx,strings.TrimSpace(a["query"]),action=="youtube_channel")
  if action=="youtube_play"&&r["ok"]==true{
   // Give Chrome a short chance to load. Failure to play must not be reported as success.
   select{case <-ctx.Done():r["playback_confirmed"]=false;return r;case <-time.After(150*time.Millisecond):}
   targetURL,_:=url.Parse(r["url"].(string))
   p:=youtubePlayer(ctx,"video_play",targetURL.Query().Get("v"));r["playback_confirmed"]=p["ok"]==true
   if p["ok"]==true{r["note"]="Воспроизведение подтверждено"}else{r["note"]="Видео открыто, воспроизведение не подтверждено"}
  }
  return r
 case "video_play","video_pause","video_fullscreen","video_exit_fullscreen":return youtubePlayer(ctx,action,"")
 case "tab_next","tab_previous":
  status,e:=macScript(ctx,chromeTabScript,action);if e!=nil{return failure(e)};if status!="switched"{return failure(errors.New("Не удалось переключить вкладку"))};return ok(object{"status":"switched"})
 default:return browserV15(ctx,a)
 }
 if e!=nil{return failure(e)}
 if e=openChromeURL(ctx,target);e!=nil{return failure(e)}
 return ok(object{"status":"opened","note":"Chrome принял адрес, загрузка страницы не проверена"})
}
