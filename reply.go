package main

import(
 "context"
 "crypto/rand"
 "encoding/binary"
 "encoding/json"
 "errors"
 "net/http"
 "os"
 "path/filepath"
 "strconv"
 "strings"
 "time"

 "github.com/gotd/td/tg"
)

type replyBudget struct{
 Day string `json:"day"`
 Last time.Time `json:"last"`
 Recipients map[string]bool `json:"recipients"`
}
func checkReplyBudget(b replyBudget,recipient string,now time.Time)error{
 if b.Day!=now.UTC().Format("2006-01-02"){return nil}
 if b.Recipients[recipient]{return errors.New("Этому заказчику сегодня уже отправляли отклик")}
 if len(b.Recipients)>=5{return errors.New("Дневной лимит тестового режима: 5 откликов")}
 if !b.Last.IsZero()&&now.Sub(b.Last)<time.Minute{return errors.New("Между откликами должна пройти минута")}
 return nil
}
func readReplyBudget(dir string)(replyBudget,error){
 var b replyBudget;f,e:=os.Open(filepath.Join(dir,"reply-budget.json"));if os.IsNotExist(e){return b,nil};if e!=nil{return b,e};defer f.Close()
 e=decodeBoundedJSON(f,32<<10,&b);return b,e
}
func reserveReply(dir,recipient string,now time.Time)error{
 b,e:=readReplyBudget(dir);if e!=nil{return e};if e=checkReplyBudget(b,recipient,now);e!=nil{return e}
 day:=now.UTC().Format("2006-01-02");if b.Day!=day||b.Recipients==nil{b=replyBudget{Day:day,Recipients:map[string]bool{}}}
 b.Recipients[recipient]=true;b.Last=now
 f,e:=os.CreateTemp(dir,".reply-budget-");if e!=nil{return e};defer os.Remove(f.Name());e=json.NewEncoder(f).Encode(b);if e==nil{e=f.Sync()};closeErr:=f.Close();if e!=nil{return e};if closeErr!=nil{return closeErr}
 if e=os.Rename(f.Name(),filepath.Join(dir,"reply-budget.json"));e!=nil{return e};df,e:=os.Open(dir);if e!=nil{return e};defer df.Close();return df.Sync()
}
func replyRecipient(ctx context.Context,api *tg.Client,l Lead)(*tg.InputPeerUser,error){
 if l.Source!="telegram-personal"||l.State!="draft"||l.Draft==""||l.Contact==""{return nil,errors.New("Нет подтверждённого автора заявки")}
 parts:=strings.Split(strings.TrimPrefix(l.URL,"https://t.me/"),"/")
 idParts:=strings.Split(l.ID,":");if !strings.HasPrefix(l.URL,"https://t.me/")||len(parts)!=2||len(idParts)!=2||!username.MatchString(parts[0])||parts[1]!=idParts[1]{return nil,errors.New("Некорректная ссылка на заявку")}
 channelID,e:=strconv.ParseInt(idParts[0],10,64);if e!=nil||channelID<=0{return nil,errors.New("Некорректный канал")}
 mid,e:=strconv.Atoi(parts[1]);if e!=nil||mid<=0{return nil,errors.New("Некорректное сообщение")}
 resolved,e:=api.ContactsResolveUsername(ctx,&tg.ContactsResolveUsernameRequest{Username:parts[0]});if e!=nil{return nil,errors.New("Не удалось перепроверить источник")}
 target,ok:=resolved.Peer.(*tg.PeerChannel);if !ok||target.ChannelID!=channelID{return nil,errors.New("Источник изменился")}
 var channel *tg.InputChannel
 for _,item:=range resolved.Chats{if ch,ok:=item.(*tg.Channel);ok&&ch.ID==channelID{if hash,ok:=ch.GetAccessHash();ok{channel=&tg.InputChannel{ChannelID:channelID,AccessHash:hash}}}}
 if channel==nil{return nil,errors.New("Нет доступа к источнику")}
 result,e:=api.ChannelsGetMessages(ctx,&tg.ChannelsGetMessagesRequest{Channel:channel,ID:[]tg.InputMessageClass{&tg.InputMessageID{ID:mid}}});if e!=nil{return nil,errors.New("Не удалось перепроверить сообщение")}
 history,ok:=result.(channelHistory);if !ok{return nil,errors.New("Сообщение недоступно")}
 var authorID int64
 for _,item:=range history.GetMessages(){m,ok:=item.(*tg.Message);if !ok||m.ID!=mid||m.Out||m.Message!=l.Message{continue};peer,ok:=m.PeerID.(*tg.PeerChannel);if !ok||peer.ChannelID!=channelID{continue};if from,ok:=m.GetFromID();ok{if author,ok:=from.(*tg.PeerUser);ok{authorID=author.UserID}}}
 if authorID<=0{return nil,errors.New("Заявка изменена, удалена или автор скрыт")}
 for _,item:=range history.GetUsers(){u,ok:=item.(*tg.User);if !ok||u.ID!=authorID||u.Bot||u.Self{continue};name,ok:=u.GetUsername();if !ok||!strings.EqualFold(name,l.Contact){continue};if hash,ok:=u.GetAccessHash();ok{return &tg.InputPeerUser{UserID:u.ID,AccessHash:hash},nil}}
 return nil,errors.New("Автор заявки изменился или не подтверждён")
}
func sentReplyID(res tg.UpdatesClass,randomID int64)int64{
 if v,ok:=res.(*tg.UpdateShortSentMessage);ok{return int64(v.ID)}
 var updates []tg.UpdateClass
 switch v:=res.(type){case *tg.Updates:updates=v.Updates;case *tg.UpdatesCombined:updates=v.Updates}
 for _,u:=range updates{if m,ok:=u.(*tg.UpdateMessageID);ok&&m.RandomID==randomID{return int64(m.ID)}}
 return 0
}
func(a *App)handleReply(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var q struct{ID string `json:"id"`;Confirm bool `json:"confirm"`}
 if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,4096),4096,&q);e!=nil||!q.Confirm||q.ID==""||len(q.ID)>128{output(w,400,map[string]string{"error":"Подтверди конкретный отклик"});return}
 if !a.replyMu.TryLock(){output(w,409,map[string]string{"error":"Другой отклик уже обрабатывается"});return};defer a.replyMu.Unlock()
 if !a.remoteMu.TryLock(){output(w,409,map[string]string{"error":"Идёт проверка источников. Повтори позже."});return};defer a.remoteMu.Unlock()
 a.mu.Lock();store,e:=load(a.path(true));sources,se:=readSources(a.dir);enabled,pe:=providerEnabled(a.dir,"telegram");a.mu.Unlock()
 if e!=nil||se!=nil||pe!=nil||!enabled{output(w,400,map[string]string{"error":"Источник или база недоступны"});return}
 var lead Lead
 for _,l:=range store.Rows{if l.ID==q.ID&&l.Source=="telegram-personal"&&l.State=="draft"{lead=l;break}}
 published,ok:=recordTime(lead.Published);if !ok||time.Since(published)>24*time.Hour||published.After(time.Now())||lead.Contact==""||lead.Draft==""{output(w,400,map[string]string{"error":"Отклик разрешён только на свежую заявку с подтверждённым автором"});return}
 allowed:=false;for _,s:=range sources{if strings.HasPrefix(lead.URL,s.URL+"/"){allowed=true;break}}
 if !allowed{output(w,400,map[string]string{"error":"Источник больше не подключён"});return}
 p:=&a.personal;p.mu.Lock();api,parent:=p.api,p.ctx;p.mu.Unlock()
 if api==nil||parent==nil{output(w,409,map[string]string{"error":"Подключи личный Telegram"});return}
 ctx,cancel:=context.WithTimeout(parent,45*time.Second);defer cancel()
 target,e:=replyRecipient(ctx,api,lead);if e!=nil{output(w,400,map[string]string{"error":e.Error()});return}
 recipient:=strconv.FormatInt(target.UserID,10)
 budget,e:=readReplyBudget(a.dir);if e!=nil{output(w,500,map[string]string{"error":"Журнал откликов недоступен"});return};if e=checkReplyBudget(budget,recipient,time.Now());e!=nil{output(w,409,map[string]string{"error":e.Error()});return}
 mid,repeated,e:=deliverOnceTo(a.dir,"replies-v1",recipient,lead.Source,lead.ID,func()(int64,error){
  if e:=reserveReply(a.dir,recipient,time.Now());e!=nil{return 0,e}
  var b [8]byte;if _,e:=rand.Read(b[:]);e!=nil{return 0,e};randomID:=int64(binary.LittleEndian.Uint64(b[:]))
  if randomID==0{return 0,errors.New("random ID unavailable")}
  res,e:=api.MessagesSendMessage(ctx,&tg.MessagesSendMessageRequest{Peer:target,Message:lead.Draft,RandomID:randomID,NoWebpage:true});if e!=nil{return 0,e}
  return sentReplyID(res,randomID),nil
 })
 if e!=nil{output(w,409,map[string]string{"error":"Отправка не подтверждена. Проверь диалог в Telegram; повтор этой заявки заблокирован."});return}
 output(w,200,map[string]any{"message_id":mid,"already_sent":repeated})
}
