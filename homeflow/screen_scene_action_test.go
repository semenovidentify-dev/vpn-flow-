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
