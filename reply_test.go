package main
import("testing";"time";"github.com/gotd/td/tg")
func TestReplyBudget(t *testing.T){
 dir:=t.TempDir();now:=time.Date(2026,12,6,0,0,0,0,time.UTC)
 if e:=reserveReply(dir,"1",now);e!=nil{t.Fatal(e)}
 if e:=reserveReply(dir,"1",now.Add(2*time.Minute));e==nil{t.Fatal("same author twice")}
 if e:=reserveReply(dir,"2",now.Add(time.Second));e==nil{t.Fatal("rate limit")}
 for i,recipient:=range []string{"2","3","4","5"}{if e:=reserveReply(dir,recipient,now.Add(time.Duration(i+1)*time.Minute));e!=nil{t.Fatal(e)}}
 if e:=reserveReply(dir,"6",now.Add(10*time.Minute));e==nil{t.Fatal("daily limit")}
 if e:=reserveReply(dir,"1",now.Add(24*time.Hour));e!=nil{t.Fatal(e)}
}
func TestReplyConfirmationID(t *testing.T){
 if got:=sentReplyID(&tg.UpdateShortSentMessage{ID:7},1);got!=7{t.Fatal(got)}
 if got:=sentReplyID(&tg.Updates{Updates:[]tg.UpdateClass{&tg.UpdateMessageID{ID:8,RandomID:2}}},1);got!=0{t.Fatal("wrong random ID")}
 if got:=sentReplyID(&tg.Updates{Updates:[]tg.UpdateClass{&tg.UpdateMessageID{ID:8,RandomID:2}}},2);got!=8{t.Fatal(got)}
}
