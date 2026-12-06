package main
import (
 "context"
 "errors"
 "net/url"
 "strconv"
 "strings"
 "sync"
 "time"
)
const chromeNavigateYouTubeScript=`on run argv
set expectedPage to item 1 of argv
set targetPage to item 2 of argv
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set t to active tab of front window
 if URL of t is not expectedPage then return "changed"
 if expectedPage does not start with "https://www.youtube.com/" and expectedPage does not start with "https://youtube.com/" then return "protected"
 set URL of t to targetPage
 activate
 return "accepted"
end tell
end run`
func isYouTubePage(raw string)bool{
 u,e:=url.Parse(raw)
 return e==nil&&u.Scheme=="https"&&u.User==nil&&(u.Host=="www.youtube.com"||u.Host=="youtube.com")
}
func youtubeNavigate(ctx context.Context,from,to string)error{
 if !isYouTubePage(from)||!isYouTubePage(to){return errors.New("Не подтверждён адрес YouTube")}
 if !validYouTubeTarget(to,false)&&!validYouTubeTarget(to,true)&&!(strings.HasSuffix(to,"/videos")&&validYouTubeTarget(strings.TrimSuffix(to,"/videos"),true)){return errors.New("Недопустимый адрес видео или канала")}
 if from==to{return nil}
 s,e:=macScript(ctx,chromeNavigateYouTubeScript,from,to)
 if e!=nil{return e}
 if s!="accepted"{return errors.New("Вкладка изменилась; не переключаю другую страницу")}
 return nil
}
type youtubeSnapshot struct{
 mu sync.Mutex
 page string
 until time.Time
 items []ytCandidate
}
var recentYouTube youtubeSnapshot
func validVideoItems(items []ytCandidate)[]ytCandidate{
 out:=[]ytCandidate{}
 seen:=map[string]bool{}
 for _,v:=range items{
  if len(out)==12{break}
  if !validYouTubeTarget(v.URL,false)||strings.TrimSpace(v.Title)==""||seen[v.URL]{continue}
  seen[v.URL]=true;v.Title=short(v.Title,180);out=append(out,v)
 }
 return out
}
func (s *youtubeSnapshot) save(page string,items []ytCandidate){
 s.mu.Lock();defer s.mu.Unlock()
 s.page=page;s.until=time.Now().Add(2*time.Minute);s.items=validVideoItems(items)
}
func (s *youtubeSnapshot) lookup(page string,index int)(ytCandidate,bool){
 s.mu.Lock();defer s.mu.Unlock()
 if page!=s.page||time.Now().After(s.until)||index<1||index>len(s.items){return ytCandidate{},false}
 return s.items[index-1],true
}
func (s *youtubeSnapshot) has(page string)bool{
 s.mu.Lock();defer s.mu.Unlock()
 return page==s.page&&time.Now().Before(s.until)&&len(s.items)>0
}
func youtubeList(ctx context.Context) object{
 r,e:=youtubeJS(ctx,youtubePageJS("youtube_results",0))
 if e!=nil{return failure(e)}
 if r.Status!="listed"||!isYouTubePage(r.Page){return failure(errors.New("На текущей странице пока нет доступных названий видео; открой раздел Видео или дождись загрузки"))}
 items:=validVideoItems(r.Results)
 if len(items)==0{return failure(errors.New("Названия роликов не найдены"))}
 recentYouTube.save(r.Page,items)
 out:=[]object{};for i,v:=range items{row:=object{"index":i+1,"title":v.Title};if v.Progress!=nil&&*v.Progress>=0&&*v.Progress<=100{row["progress_percent"]=*v.Progress};out=append(out,row)}
 return ok(object{"status":"listed","results":out,"note":"Список сохранён на две минуты; progress_percent — только видимый индикатор YouTube, отсутствие значения не означает, что ролик не смотрели"})
}
func playYouTubeItem(ctx context.Context,page string,item ytCandidate)object{
 if !validYouTubeTarget(item.URL,false){return failure(errors.New("Не подтверждён адрес ролика"))}
 if e:=youtubeNavigate(ctx,page,item.URL);e!=nil{return failure(e)}
 u,_:=url.Parse(item.URL)
 p:=youtubePlayer(ctx,"video_play",u.Query().Get("v"))
 note:="Видео открыто; воспроизведение не подтверждено"
 if p["ok"]==true{note="Воспроизведение подтверждено"}
 return ok(object{"status":"opened","title":short(item.Title,180),"playback_confirmed":p["ok"]==true,"note":note})
}
func youtubePick(ctx context.Context,index int)object{
 if index<1||index>12{return failure(errors.New("Укажи номер видео от 1 до 12"))}
 current,e:=youtubeJS(ctx,youtubePageJS("youtube_current",0));if e!=nil{return failure(e)}
 if current.Status!="current"||!isYouTubePage(current.Page){return failure(errors.New("Открой страницу YouTube"))}
 if v,ok:=recentYouTube.lookup(current.Page,index);ok{return playYouTubeItem(ctx,current.Page,v)}
 if recentYouTube.has(current.Page){return failure(errors.New("В сохранённом списке нет такого номера"))}
 r,e:=youtubeJS(ctx,youtubePageJS("youtube_pick",index));if e!=nil{return failure(e)}
 if r.Status!="matched"||r.Page!=current.Page{return failure(errors.New("Ролик с таким номером не найден или страница изменилась"))}
 return playYouTubeItem(ctx,r.Page,ytCandidate{Title:r.Title,URL:r.URL})
}
func sameYouTubePage(actual,expected string)bool{
 if !isYouTubePage(actual)||!isYouTubePage(expected){return false}
 a,_:=url.Parse(actual);b,_:=url.Parse(expected)
 ap,bp:=strings.TrimSuffix(a.Path,"/"),strings.TrimSuffix(b.Path,"/")
 if ap==bp{return true}
 if validYouTubeTarget(expected,true)&&strings.TrimSuffix(ap,"/featured")==bp{return true}
 return false
}
func waitYouTubePage(ctx context.Context,expected string,action string)(ytResult,error){
 deadline:=time.Now().Add(4*time.Second)
 for{
  if ctx.Err()!=nil{return ytResult{},ctx.Err()}
  r,e:=youtubeJS(ctx,youtubePageJS(action,0));if e!=nil{return r,e}
  if sameYouTubePage(r.Page,expected){
   if action!="youtube_results"||r.Status=="listed"{return r,nil}
  }
  if time.Now().After(deadline){return ytResult{},errors.New("Страница открыта, но названия роликов пока не загрузились")}
  select{case <-ctx.Done():return ytResult{},ctx.Err();case <-time.After(180*time.Millisecond):}
 }
}
func youtubeChannelVideos(ctx context.Context,expected string,playFirst bool)object{
 var r ytResult;var e error
 if expected!=""{r,e=waitYouTubePage(ctx,expected,"youtube_channel_videos")}else{r,e=youtubeJS(ctx,youtubePageJS("youtube_channel_videos",0))}
 if e!=nil{return failure(e)}
 if r.Status!="matched"||!validYouTubeTarget(strings.TrimSuffix(r.URL,"/videos"),true){return failure(errors.New("Сейчас не открыта страница канала YouTube"))}
 if e=youtubeNavigate(ctx,r.Page,r.URL);e!=nil{return failure(e)}
 if !playFirst{return ok(object{"status":"opened","note":"Открыт раздел Видео текущего канала"})}
 list,e:=waitYouTubePage(ctx,r.URL,"youtube_results");if e!=nil{return failure(e)}
 items:=validVideoItems(list.Results)
 if len(items)==0{return failure(errors.New("В разделе Видео не найдено доступных названий"))}
 recentYouTube.save(list.Page,items)
 result:=playYouTubeItem(ctx,list.Page,items[0])
 if result["ok"]==true{result["selection"]="Первый ролик в текущем порядке раздела Видео; хронологию отдельно не проверял"}
 return result
}
func browserV15(ctx context.Context,a map[string]string)object{
 switch a["action"]{
 case "youtube_results":return youtubeList(ctx)
 case "youtube_pick":
  i,e:=strconv.Atoi(a["value"]);if e!=nil{return failure(errors.New("Укажи номер видео"))};return youtubePick(ctx,i)
 case "youtube_current":
  r,e:=youtubeJS(ctx,youtubePageJS("youtube_current",0));if e!=nil{return failure(e)}
  if r.Status!="current"{return failure(errors.New("Активная вкладка не YouTube"))}
  kind:="page";if u,e:=url.Parse(r.Page);e==nil{if u.Path=="/watch"{kind="video"}else if strings.HasPrefix(u.Path,"/@")||strings.HasPrefix(u.Path,"/channel/"){kind="channel"}else if u.Path=="/results"{kind="search"}}
  return ok(object{"status":"current","kind":kind,"title":short(r.Title,180)})
 case "youtube_channel_videos":return youtubeChannelVideos(ctx,"",false)
 case "youtube_channel_latest":return youtubeChannelVideos(ctx,"",true)
 case "youtube_channel_play":
  r:=youtubeSelect(ctx,strings.TrimSpace(a["query"]),true)
  if r["ok"]!=true{return r}
  expected,_:=r["url"].(string);if !validYouTubeTarget(expected,true){return failure(errors.New("Канал не подтверждён"))}
  return youtubeChannelVideos(ctx,expected,true)
 case "tab_new":return newBrowserTab(ctx,a["url"])
 default:return browserV14(ctx,a)
 }
}
const desktopContextScript=`tell application "System Events"
 set p to first application process whose frontmost is true
 return name of p
end tell`
func desktopContext(ctx context.Context)object{
 name,e:=macScript(ctx,desktopContextScript);if e!=nil{return failure(e)}
 // Only app name, not window titles, document contents or URLs.
 return ok(object{"app":short(name,100),"note":"Только активное приложение, не содержимое экрана"})
}
