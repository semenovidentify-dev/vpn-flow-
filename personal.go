package main

import (
 "context"
 "encoding/json"
 "errors"
 "fmt"
 "net/http"
 "regexp"
 "strconv"
 "strings"
 "sync"
 "time"

 "github.com/gotd/td/session"
 "github.com/gotd/td/telegram"
 "github.com/gotd/td/telegram/auth"
 "github.com/gotd/td/telegram/dcs"
 "github.com/gotd/td/tg"
)

type personalStatus struct {
 Phase string `json:"phase"`
 Name string `json:"name,omitempty"`
 Error string `json:"error,omitempty"`
}
type personalState struct {
 mu sync.Mutex
 status personalStatus
 done chan struct{}
 closing bool
 cancel context.CancelFunc
 answer chan string
 api *tg.Client
 ctx context.Context
}
type personalConfig struct {
 APIID int `json:"api_id"`
 APIHash string `json:"api_hash"`
}
type personalRequest struct {
 Action string `json:"action"`
 personalConfig
 Phone string `json:"phone"`
 Value string `json:"value"`
}
var telegramAppHash=regexp.MustCompile("^[A-Fa-f0-9]{32}$")
var telegramPhone=regexp.MustCompile("^\\+[0-9]{7,15}$")
var telegramCode=regexp.MustCompile("^[0-9]{3,10}$")
func(a *App)personalSnapshot()personalStatus{
 p:=&a.personal;p.mu.Lock();defer p.mu.Unlock()
 v:=p.status;if v.Phase==""{v.Phase="disconnected"};return v
}
func(a *App)personalReady()bool{p:=&a.personal;p.mu.Lock();defer p.mu.Unlock();return p.api!=nil&&p.ctx!=nil&&p.ctx.Err()==nil&&p.status.Phase=="connected"}
func(a *App)cancelPersonal(){a.stopPersonal(false)}
func(a *App)stopPersonal(closing bool)<-chan struct{}{
 p:=&a.personal;p.mu.Lock();defer p.mu.Unlock()
 if closing{p.closing=true}
 if p.cancel!=nil{p.cancel()}
 return p.done
}
func(a *App)personalKey()string{return key(a.dir)+"-personal"}
type userSessionVault struct{v connectionVault;k string}
func(s userSessionVault)LoadSession(ctx context.Context)([]byte,error){
 if ctx.Err()!=nil{return nil,ctx.Err()};b,e:=s.v.Load(s.k);if errors.Is(e,errNoConnection){return nil,session.ErrNotFound};return b,e
}
func(s userSessionVault)StoreSession(ctx context.Context,b []byte)error{
 if ctx.Err()!=nil{return ctx.Err()};if len(b)>256<<10{return errors.New("session too large")};return s.v.Save(s.k,b)
}
type personalAuth struct{p *personalState;phone string}
func(x personalAuth)Phone(context.Context)(string,error){return x.phone,nil}
func(x personalAuth)Code(ctx context.Context,_ *tg.AuthSentCode)(string,error){return x.ask(ctx,"code")}
func(x personalAuth)Password(ctx context.Context)(string,error){return x.ask(ctx,"password")}
func(x personalAuth)AcceptTermsOfService(context.Context,tg.HelpTermsOfService)error{return errors.New("account creation not supported")}
func(x personalAuth)SignUp(context.Context)(auth.UserInfo,error){return auth.UserInfo{},errors.New("account creation not supported")}
func(x personalAuth)ask(ctx context.Context,phase string)(string,error){
 ch:=make(chan string,1);x.p.mu.Lock();x.p.answer=ch;x.p.status.Phase=phase;x.p.mu.Unlock()
 defer func(){x.p.mu.Lock();if x.p.answer==ch{x.p.answer=nil};x.p.mu.Unlock()}()
 select{case <-ctx.Done():return "",ctx.Err();case value:=<-ch:return value,nil}
}
func(a *App)handlePersonal(w http.ResponseWriter,r *http.Request){
 if r.Method=="GET"{output(w,200,a.personalSnapshot());return}
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q personalRequest
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,8192),8192,&q);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return}
 p:=&a.personal
 switch q.Action{
 case "answer":
  p.mu.Lock();phase:=p.status.Phase;ch:=p.answer
  if ch==nil||(phase!="code"&&phase!="password")||(phase=="code"&&!telegramCode.MatchString(q.Value))||(phase=="password"&&(q.Value==""||len(q.Value)>1024)){p.mu.Unlock();output(w,400,map[string]string{"error":"Сейчас не ожидается такой код или пароль"});return}
  p.answer=nil;p.status.Phase="connecting";ch<-q.Value;p.mu.Unlock();output(w,200,a.personalSnapshot());return
 case "disconnect":
  if a.monitorSnapshot().Running{output(w,409,map[string]string{"error":"Сначала останови поиск"});return}
  a.cancelPersonal();output(w,200,a.personalSnapshot());return
 case "forget":
  p.mu.Lock();defer p.mu.Unlock()
  if p.done!=nil||a.monitorSnapshot().Running{output(w,409,map[string]string{"error":"Сначала останови поиск и отключи аккаунт"});return}
  v:=a.vault();k:=a.personalKey();if v.Delete(k+"-session")!=nil||v.Delete(k+"-config")!=nil{output(w,500,map[string]string{"error":"Не удалось удалить сохранённую сессию"});return}
  p.status=personalStatus{Phase:"disconnected"};output(w,200,p.status);return
 case "connect","restore":
 default:output(w,400,map[string]string{"error":"Неизвестное действие"});return
 }
 p.mu.Lock()
 if p.closing||p.done!=nil{p.mu.Unlock();output(w,409,map[string]string{"error":"Подключение уже активно или приложение завершает работу"});return}
 v:=a.vault();k:=a.personalKey()
 if q.Action=="restore"{
  b,e:=v.Load(k+"-config");if e!=nil||json.Unmarshal(b,&q.personalConfig)!=nil{p.mu.Unlock();output(w,400,map[string]string{"error":"Нет сохранённого аккаунта. Войди один раз."});return}
 }else{
  if !telegramPhone.MatchString(q.Phone){p.mu.Unlock();output(w,400,map[string]string{"error":"Введите телефон в международном формате"});return}
  _,e:=v.Load(k+"-config");if e==nil{p.mu.Unlock();output(w,409,map[string]string{"error":"Восстанови сохранённый аккаунт или удали его перед новым входом"});return}
  if !errors.Is(e,errNoConnection){p.mu.Unlock();output(w,500,map[string]string{"error":"Связка ключей недоступна"});return}
  if v.Delete(k+"-session")!=nil{p.mu.Unlock();output(w,500,map[string]string{"error":"Не удалось подготовить новую сессию"});return}
 }
 if q.APIID<=0||!telegramAppHash.MatchString(q.APIHash){p.mu.Unlock();output(w,400,map[string]string{"error":"Проверь API ID и API hash"});return}
 ctx,cancel:=context.WithCancel(context.Background());p.done=make(chan struct{});p.cancel=cancel;p.status=personalStatus{Phase:"connecting"};status:=p.status;p.mu.Unlock()
 go a.runPersonal(ctx,q,v,k)
 output(w,200,status)
}
func(a *App)runPersonal(ctx context.Context,q personalRequest,v connectionVault,k string){
 p:=&a.personal
 defer func(){p.mu.Lock();defer p.mu.Unlock();canceled:=ctx.Err()!=nil;if p.cancel!=nil{p.cancel()};p.api=nil;p.ctx=nil;p.answer=nil;p.cancel=nil;close(p.done);p.done=nil;if canceled{p.status=personalStatus{Phase:"disconnected"}}}()
 // NoUpdates mode reads only explicitly selected channels, without importing contacts or chats.
 opts:=telegram.Options{SessionStorage:userSessionVault{v,k+"-session"},NoUpdates:true}
 // Only Go integration tests can set this internal field; never switch
 // the normal user's client to test DCs or reuse production credentials.
 if a.personalTestDC>=1&&a.personalTestDC<=3{opts.DC=a.personalTestDC;opts.DCList=dcs.Test()}
 c:=telegram.NewClient(q.APIID,q.APIHash,opts)
 e:=c.Run(ctx,func(runCtx context.Context)error{
  loginCtx,cancel:=context.WithTimeout(runCtx,5*time.Minute);defer cancel()
  st,e:=c.Auth().Status(loginCtx);if e!=nil{return e}
  if !st.Authorized{
   if q.Action=="restore"{return errors.New("authorization expired")}
   if e=auth.NewFlow(personalAuth{p,q.Phone},auth.SendCodeOptions{}).Run(loginCtx,c.Auth());e!=nil{return e}
   st,e=c.Auth().Status(loginCtx);if e!=nil{return e}
  }
  if !st.Authorized||st.User==nil||st.User.Bot{return errors.New("not a user account")}
  b,e:=json.Marshal(q.personalConfig);if e!=nil{return e};if e=v.Save(k+"-config",b);e!=nil{return e}
  name,_:=st.User.GetUsername();if name!=""{name="@"+name}else{name="Личный аккаунт"}
  p.mu.Lock();p.api=c.API();p.ctx=runCtx;p.status=personalStatus{Phase:"connected",Name:name};p.mu.Unlock()
  cancel()
  <-runCtx.Done();return runCtx.Err()
 })
 if e!=nil&&ctx.Err()==nil{p.mu.Lock();p.status=personalStatus{Phase:"error",Error:"Не удалось подключиться к Telegram. Проверь данные, код или сеть. При истёкшей сессии удали её и войди снова."};p.mu.Unlock()}
}

const personalSourceLimit=12
const personalHistoryLimit=100
const personalHistoryPages=5
type channelHistory interface{GetMessages() []tg.MessageClass;GetUsers() []tg.UserClass}
func channelRecords(name string,channelID int64,history channelHistory,cutoff time.Time)([]Record,bool){
 users:=map[int64]string{}
 for _,item:=range history.GetUsers(){u,ok:=item.(*tg.User);if !ok||u.Bot{continue};n,ok:=u.GetUsername();if ok&&username.MatchString(n){users[u.ID]=n}}
 rows:=[]Record{};complete:=len(history.GetMessages())<personalHistoryLimit
 for _,item:=range history.GetMessages(){
  m,ok:=item.(*tg.Message);if !ok{continue};date:=time.Unix(int64(m.Date),0).UTC()
  if date.Before(cutoff){complete=true;continue}
  if m.Out||m.ID<=0||strings.TrimSpace(m.Message)==""||len(m.Message)>100000{continue}
  peer,ok:=m.PeerID.(*tg.PeerChannel);if !ok||peer.ChannelID!=channelID{continue}
  row:=Record{ID:strconv.FormatInt(channelID,10)+":"+strconv.Itoa(m.ID),Message:m.Message,Date:date.Format(time.RFC3339),Link:"https://t.me/"+name+"/"+strconv.Itoa(m.ID),Resource:"Telegram"}
  if from,ok:=m.GetFromID();ok{if author,ok:=from.(*tg.PeerUser);ok&&users[author.UserID]!=""{row.UserLink="https://t.me/"+users[author.UserID]}}
  rows=append(rows,row)
 }
 return rows,complete
}
// Read history in bounded pages, checking progress even when a page contains
// service messages or deleted-message placeholders. Partial results are never
// presented as a complete search.
type historyPageFetch func(offset int)(channelHistory,error)
func readPersonalHistory(name string,channelID int64,cutoff time.Time,fetch historyPageFetch)([]Record,error){
 rows:=[]Record{}
 offset:=0
 for page:=0;page<personalHistoryPages;page++{
  h,e:=fetch(offset);if e!=nil{return rows,e}
  if h==nil{return rows,errors.New("Неполный ответ Telegram")}
  msgs:=h.GetMessages()
  if len(msgs)>personalHistoryLimit{return rows,errors.New("Некорректный размер страницы Telegram")}
  minID:=0
  for _,m:=range msgs{
   if m==nil{continue}
   id:=m.GetID()
   if id<=0{continue}
   if offset>0&&id>=offset{return rows,errors.New("Telegram вернул повторную страницу")}
   if minID==0||id<minID{minID=id}
  }
  pageRows,complete:=channelRecords(name,channelID,h,cutoff)
  rows=append(rows,pageRows...)
  if complete{return rows,nil}
  if minID<=0{return rows,errors.New("Не удалось продолжить чтение Telegram")}
  offset=minID
 }
 return rows,fmt.Errorf("Достигнут лимит %d сообщений за проверку",personalHistoryLimit*personalHistoryPages)
}
func(a *App)fetchPersonal(stop <-chan struct{},cutoff time.Time)([]Record,string,error){
 p:=&a.personal;p.mu.Lock();api,parent:=p.api,p.ctx;p.mu.Unlock()
 if api==nil||parent==nil{return nil,"",errors.New("Подключи личный Telegram")}
 ctx,cancel:=context.WithTimeout(parent,90*time.Second);defer cancel()
 go func(){select{case <-stop:cancel();case <-ctx.Done():}}()
 a.mu.Lock();sources,e:=readSources(a.dir);a.mu.Unlock()
 if e!=nil{return nil,"",errors.New("Не удалось прочитать список каналов")}
 if len(sources)==0||len(sources)>personalSourceLimit{return nil,"",fmt.Errorf("Добавь от 1 до %d каналов для первого теста",personalSourceLimit)}
 all:=[]Record{}
 for i,s:=range sources{
  if i>0{t:=time.NewTimer(2*time.Second);select{case <-ctx.Done():t.Stop();return nil,"",ctx.Err();case <-t.C:}}
  name:=strings.TrimPrefix(s.URL,"https://t.me/");if !username.MatchString(name){return all,"Некорректный источник",nil}
  resolved,e:=api.ContactsResolveUsername(ctx,&tg.ContactsResolveUsernameRequest{Username:name});if e!=nil{return all,"Не удалось открыть @"+name+". Поиск остановлен, чтобы не пропустить заказы.",nil}
  target,ok:=resolved.Peer.(*tg.PeerChannel);if !ok{return all,"@"+name+" — не публичный канал или группа",nil}
  var peer *tg.InputPeerChannel
  for _,item:=range resolved.Chats{if ch,ok:=item.(*tg.Channel);ok&&ch.ID==target.ChannelID{if hash,ok:=ch.GetAccessHash();ok{peer=&tg.InputPeerChannel{ChannelID:ch.ID,AccessHash:hash}}}}
  if peer==nil{return all,"Нет доступа к @"+name,nil}
  rows,e:=readPersonalHistory(name,target.ChannelID,cutoff,func(offset int)(channelHistory,error){
   if offset>0{
    t:=time.NewTimer(time.Second)
    select{case <-ctx.Done():t.Stop();return nil,ctx.Err();case <-t.C:}
   }
   history,e:=api.MessagesGetHistory(ctx,&tg.MessagesGetHistoryRequest{Peer:peer,Limit:personalHistoryLimit,OffsetID:offset})
   if e!=nil{return nil,errors.New("Telegram ограничил или не завершил чтение")}
   h,ok:=history.(channelHistory);if !ok{return nil,errors.New("Неполный ответ Telegram")}
   return h,nil
  })
  all=append(all,rows...)
  if e!=nil{return all,"@"+name+": "+e.Error()+". Поиск приостановлен, чтобы не скрывать пропуски.",nil}
 }
 return all,"",nil
}
