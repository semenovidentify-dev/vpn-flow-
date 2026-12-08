package main

import (
 "context"
 "errors"
 "testing"
 "time"
)

func newScreenActionFixture()*screenStore{
 return &screenStore{snapshotID:"fixture",app:"FixtureApp",pid:"42",window:"Fixture window",expires:time.Now().Add(time.Minute),controls:[]screenControl{{Index:1,Label:"Play",Role:"AXButton"}}}
}

func TestScreenSnapshotConsumedOnAnyPressAttempt(t *testing.T){
 for _,tc:=range []struct{name,status string;err error;wantOK bool}{
  {"accepted","press_accepted",nil,true},
  {"uncertain","",errors.New("AX timeout"),false},
  {"rejected","window_changed",nil,false},
 }{
  t.Run(tc.name,func(t *testing.T){
   s:=newScreenActionFixture()
   p:=s.prepare("fixture","1")
   id,ok:=p["id"].(string);if !ok||id==""{t.Fatal(p)}
   calls:=0
   perform:=func(_ context.Context,app,pid,window,role,label string)(string,error){
    calls++
    if app!="FixtureApp"||pid!="42"||window!="Fixture window"||role!="AXButton"||label!="Play"{t.Fatal(app,pid,window,role,label)}
    return tc.status,tc.err
   }
   if r:=s.pressWith(context.Background(),id,perform);r["ok"]!=tc.wantOK{t.Fatal(r)}
   if r:=s.prepare("fixture","1");r["ok"]!=false{t.Fatal("old snapshot accepted",r)}
   if r:=s.pressWith(context.Background(),id,perform);r["ok"]!=false{t.Fatal("replayed proposal",r)}
   if r:=s.proposalView(id);r["ok"]!=false{t.Fatal("old proposal visible",r)}
   if calls!=1||s.snapshotID!=""||len(s.controls)!=0{t.Fatal(calls,s.snapshotID,s.controls)}
  })
 }
}

func TestScreenFailedRefreshInvalidatesPriorObservation(t *testing.T){
 s:=newScreenActionFixture()
 p:=s.prepare("fixture","1")
 id,ok:=p["id"].(string);if !ok{t.Fatal(p)}
 result:=s.inspectWith(context.Background(),func(context.Context)(string,string,string,[]screenControl,error){
  return "","","",nil,errors.New("AX unavailable")
 })
 if result["ok"]!=false{t.Fatal(result)}
 if r:=s.prepare("fixture","1");r["ok"]!=false{t.Fatal(r)}
 if r:=s.proposalView(id);r["ok"]!=false{t.Fatal(r)}
}

func TestScreenBusyRejectsConcurrentMutationAndInspection(t *testing.T){
 s:=newScreenActionFixture()
 p:=s.prepare("fixture","1")
 id,ok:=p["id"].(string);if !ok{t.Fatal(p)}
 entered,release,done:=make(chan struct{}),make(chan struct{}),make(chan object,1)
 go func(){
  done<-s.pressWith(context.Background(),id,func(context.Context,string,string,string,string,string)(string,error){
   close(entered);<-release;return "press_accepted",nil
  })
 }()
 defer close(release)
 select{case <-entered:case <-time.After(time.Second):t.Fatal("press did not start")}
 if r:=s.inspectWith(context.Background(),func(context.Context)(string,string,string,[]screenControl,error){
  t.Fatal("concurrent inspection invoked");return "","","",nil,nil
 });r["ok"]!=false{t.Fatal(r)}
 if r:=s.prepare("fixture","1");r["ok"]!=false{t.Fatal(r)}
 if r:=s.scene(context.Background(),false);r["ok"]!=false{t.Fatal(r)}
 if r:=s.pressWith(context.Background(),id,func(context.Context,string,string,string,string,string)(string,error){
  t.Fatal("concurrent press invoked");return "",nil
 });r["ok"]!=false{t.Fatal(r)}
}

func TestScreenCancelledPressDoesNotDispatch(t *testing.T){
 s:=newScreenActionFixture()
 p:=s.prepare("fixture","1")
 id,ok:=p["id"].(string);if !ok{t.Fatal(p)}
 ctx,cancel:=context.WithCancel(context.Background());cancel()
 if r:=s.pressWith(ctx,id,func(context.Context,string,string,string,string,string)(string,error){
  t.Fatal("cancelled press dispatched");return "",nil
 });r["ok"]!=false{t.Fatal(r)}
}

func TestPressObservationDoesNotClaimSuccessOrRetry(t *testing.T){
 for _,tc:=range []struct{name,status string;valid,cancel bool;want string}{
  {"observed","press_accepted",true,false,"observed_not_confirmed"},
  {"unavailable","press_accepted",false,false,"unconfirmed"},
  {"cancelled after dispatch","press_accepted",true,true,"unconfirmed"},
  {"rejected","window_changed",true,false,""},
 }{
  t.Run(tc.name,func(t *testing.T){
   s:=newScreenActionFixture();p:=s.prepare("fixture","1");id,hasID:=p["id"].(string);if !hasID{t.Fatal(p)}
   ctx,cancel:=context.WithCancel(context.Background());defer cancel()
   calls,reads:=0,0
   r:=s.pressObserved(ctx,id,func(context.Context,string,string,string,string,string)(string,error){
    calls++;if tc.cancel{cancel()};return tc.status,nil
   },func(_ context.Context,pid string)object{
    reads++;if pid!="42"{t.Fatal(pid)}
    if s.operationMu.TryLock(){s.operationMu.Unlock();t.Fatal("observation outside action gate")}
    if !tc.valid{return failure(errors.New("window unavailable"))}
    return ok(object{"status":"scene_observed","window_bound":true,"semantic":ok(object{"status":"ui_structure_read"})})
   })
   if calls!=1{t.Fatal(calls)}
   if tc.want==""{if r["ok"]!=false||reads!=0{t.Fatal(r,reads)};return}
   if r["ok"]!=true||r["verification"]!=tc.want{t.Fatal(r)}
   if tc.cancel&&reads!=0||!tc.cancel&&reads!=1{t.Fatal(reads)}
   if (r["post_observation"]!=nil)!=(tc.want=="observed_not_confirmed"){t.Fatal(r)}
   if s.prepare("fixture","1")["ok"]!=false{t.Fatal("stale snapshot")}
  })
 }
}

func TestUIPressCandidateHints(t *testing.T){
 node:=func(id int,role,label,enabled string,known bool,actions ...string)object{
  return object{"id":id,"role":role,"label":label,"enabled":enabled,"actions_known":known,"actions":actions}
 }
 tree:=[]object{
  node(0,"AXButton","Play","enabled",true,"press"),
  node(1,"AXButton","Next","enabled",true,"press"),
  node(2,"AXButton","Next","disabled",true,"press"),
  node(3,"AXButton","Delete","enabled",true,"press"),
  node(4,"AXButton","Stop","unknown",true,"press"),
  node(5,"AXButton","Pause","enabled",false,"press"),
  node(6,"AXMenuItem","Open","enabled",true,"press"),
  node(7,"AXCheckBox","Repeat","enabled",true,"press"),
  node(8,"AXButton","Volume","enabled",true,"increment"),
  node(9,"AXTextField","Secret","enabled",true,"press"),
  node(10,"AXButton","Bad\nLabel","enabled",true,"press"),
 }
 got:=uiPressCandidates(tree)
 if len(got)!=2||got[0]!=0||got[1]!=7{t.Fatal(got)}
}
