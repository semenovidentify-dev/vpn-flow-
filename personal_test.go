package main
import("context";"testing";"time";"net/http/httptest";"strings";"github.com/gotd/td/tg")
func TestPersonalChannelRecords(t *testing.T){
 now:=time.Now().UTC().Truncate(time.Second)
 channel:=&tg.PeerChannel{ChannelID:42}
 author:=&tg.User{ID:17};author.SetUsername("test_author")
 msg:=&tg.Message{ID:7,PeerID:channel,Date:int(now.Unix()),Message:"Нужен дизайнер сайта Tilda"}
 msg.SetFromID(&tg.PeerUser{UserID:17})
 old:=&tg.Message{ID:6,PeerID:channel,Date:int(now.Add(-time.Hour).Unix()),Message:"Старая заявка"}
 outgoing:=&tg.Message{ID:8,PeerID:channel,Date:int(now.Unix()),Out:true,Message:"Нужен дизайнер"}
 other:=&tg.Message{ID:9,PeerID:&tg.PeerChannel{ChannelID:99},Date:int(now.Unix()),Message:"Не тот канал"}
 h:=&tg.MessagesChannelMessages{Messages:[]tg.MessageClass{msg,old,outgoing,other},Users:[]tg.UserClass{author}}
 rows,complete:=channelRecords("example",42,h,now)
 if !complete||len(rows)!=1||rows[0].ID!="42:7"||rows[0].UserLink!="https://t.me/test_author"||rows[0].Link!="https://t.me/example/7"{t.Fatal(rows,complete)}
}
func TestPersonalPromptCancellation(t *testing.T){
 p:=&personalState{}
 ctx,cancel:=context.WithCancel(context.Background())
 done:=make(chan error,1)
 go func(){_,e:=(personalAuth{p:p}).ask(ctx,"code");done<-e}()
 deadline:=time.Now().Add(time.Second)
 for time.Now().Before(deadline){p.mu.Lock();ready:=p.answer!=nil;p.mu.Unlock();if ready{break};time.Sleep(time.Millisecond)}
 cancel()
 select{case e:=<-done:if e==nil{t.Fatal("prompt not canceled")};case <-time.After(time.Second):t.Fatal("prompt hung")}
}

func TestPersonalShutdownCancelsAndRejectsReconnect(t *testing.T){
 a:=&App{}
 ctx,cancel:=context.WithCancel(context.Background())
 defer cancel()
 done:=make(chan struct{})
 a.personal.cancel=cancel
 a.personal.done=done
 if got:=a.stopPersonal(true);got!=done{t.Fatal("worker completion not returned")}
 if ctx.Err()!=context.Canceled{t.Fatal("worker not cancelled")}
 // Simulate worker exit, then check that shutdown still prevents reconnect.
 a.personal.mu.Lock();close(done);a.personal.done=nil;a.personal.cancel=nil;a.personal.mu.Unlock()
 w:=httptest.NewRecorder()
 r:=httptest.NewRequest("POST","/api/personal",strings.NewReader(`{"action":"restore"}`))
 a.handlePersonal(w,r)
 if w.Code!=409{t.Fatal("reconnect allowed during shutdown",w.Code)}
}

func TestPersonalHistoryPagination(t *testing.T){
 now:=time.Now().UTC().Truncate(time.Second)
 makePage:=func(top,count int,date time.Time)*tg.MessagesChannelMessages{
  p:=&tg.MessagesChannelMessages{}
  for i:=0;i<count;i++{p.Messages=append(p.Messages,&tg.Message{ID:top-i,PeerID:&tg.PeerChannel{ChannelID:42},Date:int(date.Unix()),Message:"Нужен дизайнер сайта"})}
  return p
 }
 first:=makePage(250,100,now)
 second:=makePage(150,50,now)
 calls:=0
 rows,e:=readPersonalHistory("example",42,now,func(offset int)(channelHistory,error){
  calls++
  switch offset{case 0:return first,nil;case 151:return second,nil;default:t.Fatalf("unexpected offset %d",offset);return nil,nil}
 })
 if e!=nil||calls!=2||len(rows)!=150{t.Fatal("pagination",len(rows),calls,e)}
 calls=0
 rows,e=readPersonalHistory("example",42,now,func(offset int)(channelHistory,error){calls++;return first,nil})
 if e==nil||calls!=2||len(rows)!=100{t.Fatal("repeated page accepted",len(rows),calls,e)}
 calls=0
 rows,e=readPersonalHistory("example",42,now,func(offset int)(channelHistory,error){
  calls++;top:=1000;if offset>0{top=offset-1};return makePage(top,100,now),nil
 })
 if e==nil||calls!=personalHistoryPages||len(rows)!=personalHistoryPages*personalHistoryLimit{t.Fatal("page limit not enforced",len(rows),calls,e)}
 calls=0
 rows,e=readPersonalHistory("example",42,now,func(offset int)(channelHistory,error){
  calls++;return makePage(250,100,now.Add(-time.Second)),nil
 })
 if e!=nil||calls!=1||len(rows)!=0{t.Fatal("cutoff ignored",len(rows),calls,e)}
}
