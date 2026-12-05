package main

import (
 "errors"
 "net/http"
 "sort"
 "strings"
 "sync"
 "time"
)

const monitorInterval = 5*time.Minute
const monitorBatch = 10

type MonitorRequest struct {
 Action string `json:"action"`
 Mode string `json:"mode"`
 Token string `json:"token"`
 BotToken string `json:"bot_token"`
 Chat string `json:"chat"`
 Filter int `json:"filter"`
 Confirm bool `json:"confirm"`
}
type MonitorStatus struct {
 Running bool `json:"running"`
 Phase string `json:"phase"`
 Group string `json:"group,omitempty"`
 LastCheck string `json:"last_check,omitempty"`
 NextCheck string `json:"next_check,omitempty"`
 Checked int `json:"checked"`
 Delivered int `json:"delivered"`
 LastFetchMS float64 `json:"last_fetch_ms"`
 LastDeliveryMS float64 `json:"last_delivery_ms"`
 Error string `json:"error,omitempty"`
}
type monitorState struct {
 mu sync.Mutex
 status MonitorStatus
 stop,done chan struct{}
 closing bool
}
func(a *App)monitorSnapshot()MonitorStatus{
 a.monitor.mu.Lock();defer a.monitor.mu.Unlock()
 v:=a.monitor.status;if v.Phase==""{v.Phase="idle"};return v
}
func(a *App)monitorUpdate(fn func(*MonitorStatus)){a.monitor.mu.Lock();defer a.monitor.mu.Unlock();fn(&a.monitor.status)}
func(a *App)stopMonitor(closing bool)<-chan struct{}{
 a.monitor.mu.Lock();defer a.monitor.mu.Unlock()
 if closing{a.monitor.closing=true}
 if a.monitor.stop!=nil{close(a.monitor.stop);a.monitor.stop=nil;a.monitor.status.Phase="stopping";a.monitor.status.NextCheck=""}
 return a.monitor.done
}
func stopped(stop <-chan struct{})bool{select{case <-stop:return true;default:return false}}
func(a *App)handleMonitor(w http.ResponseWriter,r *http.Request){
 if r.Method=="GET"{output(w,200,a.monitorSnapshot());return}
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q MonitorRequest
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,16384),16384,&q);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return}
 if q.Action=="stop"{a.stopMonitor(false);output(w,200,a.monitorSnapshot());return}
 q.Token=strings.TrimSpace(q.Token);q.BotToken=strings.TrimSpace(q.BotToken);q.Chat=strings.TrimSpace(q.Chat)
 if q.Mode==""{q.Mode="shikari"}
 if q.Action!="start"||!q.Confirm||(q.Mode!="shikari"&&q.Mode!="telegram")||(q.Mode=="shikari"&&q.Token=="")||len(q.Token)>4096||!botTokenPattern.MatchString(q.BotToken)||!validGroupID(q.Chat)||q.Filter<0{
  output(w,400,map[string]string{"error":"Подключите Shikari и Telegram, затем подтвердите запуск"});return
 }
 provider:=q.Mode;if q.Mode=="telegram"&&!a.personalReady(){output(w,409,map[string]string{"error":"Подключи личный Telegram"});return}
 a.mu.Lock();enabled,e:=providerEnabled(a.dir,provider);a.mu.Unlock()
 if e!=nil||!enabled{output(w,409,map[string]string{"error":"Источник отключён или недоступен в настройках"});return}
 a.monitor.mu.Lock()
 if a.monitor.closing||a.monitor.status.Running{a.monitor.mu.Unlock();output(w,409,map[string]string{"error":"Поиск уже запущен или приложение завершает работу"});return}
 stop,done:=make(chan struct{}),make(chan struct{})
 a.monitor.stop,a.monitor.done=stop,done
 a.monitor.status=MonitorStatus{Running:true,Phase:"connecting"}
 v:=a.monitor.status
 a.monitor.mu.Unlock()
 go a.monitorLoop(q,stop,done,time.Now().UTC().Truncate(time.Second))
 output(w,200,v)
}
type monitorFetch func()(rows []Record,warning string,err error)
type monitorSend func(Lead)(int64,error)
func(a *App)monitorCycle(stop <-chan struct{},cutoff time.Time,chat string,fetchRows monitorFetch,send monitorSend)error{return a.monitorCycleFor(stop,cutoff,chat,"shikari","shikari",fetchRows,send)}
func(a *App)monitorCycleFor(stop <-chan struct{},cutoff time.Time,chat,source,provider string,fetchRows monitorFetch,send monitorSend)error{
 if stopped(stop){return nil}
 // An approved reply or manual import may briefly occupy the shared transport.
 if !a.remoteMu.TryLock(){return nil}
 started:=time.Now()
 records,warning,e:=fetchRows()
 fetched:=time.Now()
 a.remoteMu.Unlock()
 if e!=nil{return e}
 if stopped(stop){return nil}
 records,_=telegramOnly(records)
 a.mu.Lock()
 enabled,e:=providerEnabled(a.dir,provider)
 if e!=nil||!enabled{a.mu.Unlock();return errors.New("Источник отключён.")}
 var allowed map[string]bool
 if source=="telegram-personal"{
  allowed,e=personalAllowedSources(a.dir)
  if e!=nil{a.mu.Unlock();return errors.New("Не удалось прочитать подключённые каналы")}
  // A channel may have been removed while the network request was in progress.
  filtered:=records[:0]
  for _,r:=range records{if allowedPersonalURL(r.Link,allowed){filtered=append(filtered,r)}}
  records=filtered
 }
 s,e:=load(a.path(true));if e!=nil{a.mu.Unlock();return errors.New("Не удалось прочитать историю заказов")}
 before,seen:=len(s.Rows),len(s.Seen)
 s.ingest(records,source)
 if before!=len(s.Rows)||seen!=len(s.Seen){if e=save(a.path(true),s);e!=nil{a.mu.Unlock();return errors.New("Не удалось сохранить заказы")}}
 candidates:=[]Lead{}
 for _,l:=range s.Rows{
  if l.Source!=source||l.State!="draft"||l.Draft==""||!telegramURL(l.URL){continue}
  if allowed!=nil&&!allowedPersonalURL(l.URL,allowed){continue}
  t,ok:=recordTime(l.Published);if !ok||t.Before(cutoff)||t.After(fetched){continue}
  candidates=append(candidates,l)
 }
 a.mu.Unlock()
 a.monitorUpdate(func(v *MonitorStatus){v.Checked+=len(records);v.LastCheck=fetched.UTC().Format(time.RFC3339);v.LastFetchMS=elapsedMS(started,fetched)})
 // Partial pagination may have missed orders. Preserve the import, but pause rather than claim a complete feed.
 if warning!=""{return errors.New(warning)}
 sort.SliceStable(candidates,func(i,j int)bool{ti,_:=recordTime(candidates[i].Published);tj,_:=recordTime(candidates[j].Published);return ti.Before(tj)})
 sent:=0
 for _,l:=range candidates{
  if stopped(stop)||sent>=monitorBatch{break}
  if !a.notifyMu.TryLock(){return nil}
  if source=="telegram-personal"{
   // Recheck before reservation: removal or disabling between deliveries
   // must take effect without waiting for the next polling cycle.
   a.mu.Lock()
   current,err:=personalAllowedSources(a.dir)
   active,providerErr:=providerEnabled(a.dir,provider)
   a.mu.Unlock()
   if err!=nil||providerErr!=nil{a.notifyMu.Unlock();return errors.New("Не удалось проверить источники перед доставкой")}
   if !active{a.notifyMu.Unlock();return errors.New("Источник отключён.")}
   if !allowedPersonalURL(l.URL,current){a.notifyMu.Unlock();continue}
  }
  if stopped(stop){a.notifyMu.Unlock();return nil}
  begin:=time.Now()
  id,repeated,e:=deliverOnce(a.dir,chat,l.Source,l.ID,func()(int64,error){return send(l)})
  a.notifyMu.Unlock()
  if e!=nil{return e}
  if id>0&&!repeated{
   sent++;a.monitorUpdate(func(v *MonitorStatus){v.Delivered++;v.LastDeliveryMS=elapsedMS(begin,time.Now())})
   timer:=time.NewTimer(time.Second);select{case <-stop:timer.Stop();return nil;case <-timer.C:}
  }
 }
 return nil
}
func(a *App)monitorLoop(q MonitorRequest,stop,done chan struct{},cutoff time.Time){
 if q.Mode=="telegram"{
  from:=cutoff
  fetch:=func()([]Record,string,error){started:=time.Now().UTC();rows,w,e:=a.fetchPersonal(stop,from);if e==nil&&w==""{from=started.Add(-2*time.Minute);if from.Before(cutoff){from=cutoff}};return rows,w,e}
  a.monitorLoopWithSource(q,stop,done,cutoff,fetch,time.Minute);return
 }
 a.monitorLoopWithSource(q,stop,done,cutoff,func()([]Record,string,error){return fetchLive("https://shikari.do",q.Token,1000,5,q.Filter)},monitorInterval)
}
func(a *App)monitorLoopWithSource(q MonitorRequest,stop,done chan struct{},cutoff time.Time,fetchRows monitorFetch,interval time.Duration){
 var failure error
 defer func(){a.monitor.mu.Lock();defer a.monitor.mu.Unlock();a.monitor.status.Running=false;a.monitor.status.NextCheck="";if failure!=nil&&!stopped(stop){a.monitor.status.Phase="paused";a.monitor.status.Error=failure.Error()}else{a.monitor.status.Phase="idle"};a.monitor.stop=nil;a.monitor.done=nil;close(done)}()
 if stopped(stop){return}
 if !a.notifyMu.TryLock(){failure=errors.New("Telegram занят. Повтори запуск.");return}
 g,e:=checkTelegramGroup(a.telegramBase(),q.BotToken,q.Chat)
 a.notifyMu.Unlock()
 if e!=nil{failure=e;return};if !g.CanSend{failure=errors.New("Бот не может отправлять сообщения в выбранную группу.");return}
 a.monitorUpdate(func(v *MonitorStatus){v.Group=g.Title;v.Phase="searching"})
 send:=func(l Lead)(int64,error){return botNotify(a.telegramBase(),q.BotToken,q.Chat,notificationText(l))}
 for !stopped(stop){
  a.monitorUpdate(func(v *MonitorStatus){if v.Phase!="stopping"{v.Phase="searching"};v.NextCheck=""})
  source,provider:="shikari","shikari";if q.Mode=="telegram"{source,provider="telegram-personal","telegram"}
  if failure=a.monitorCycleFor(stop,cutoff,q.Chat,source,provider,fetchRows,send);failure!=nil{return}
  if stopped(stop){return}
  next:=time.Now().Add(interval)
  a.monitorUpdate(func(v *MonitorStatus){if v.Phase!="stopping"{v.Phase="waiting";v.NextCheck=next.UTC().Format(time.RFC3339)}})
  timer:=time.NewTimer(interval);select{case <-stop:timer.Stop();return;case <-timer.C:}
 }
}

// Caller holds a.mu when reading the current source registry.
func personalAllowedSources(dir string)(map[string]bool,error){
 sources,e:=readSources(dir);if e!=nil{return nil,e}
 allowed:=make(map[string]bool,len(sources))
 for _,item:=range sources{allowed[strings.ToLower(item.URL)]=true}
 return allowed,nil
}

// Match a canonical public channel, never a prefix of a different channel.
func allowedPersonalURL(raw string,allowed map[string]bool)bool{
 if !strings.HasPrefix(raw,"https://t.me/"){return false}
 parts:=strings.Split(strings.TrimPrefix(raw,"https://t.me/"),"/")
 if len(parts)!=2||!username.MatchString(parts[0])||parts[1]==""{return false}
 for _,ch:=range parts[1]{if ch<'0'||ch>'9'{return false}}
 return allowed["https://t.me/"+strings.ToLower(parts[0])]
}
