package main

import (
 "context"
 "errors"
 "testing"
 "time"
)

func TestObserveScreenScene(t *testing.T){
 for _,tc:=range []struct{
  name string
  image,axFail,captureFail,changeAfterAX,changeAfterImage,cancelCapture bool
  wantOK bool
  wantCaptures,wantDiscard int
 }{
  {name:"semantic only",wantOK:true},
  {name:"combined",image:true,wantOK:true,wantCaptures:1},
  {name:"visual fallback",image:true,axFail:true,wantOK:true,wantCaptures:1},
  {name:"no implicit capture",axFail:true},
  {name:"stale before image",image:true,changeAfterAX:true},
  {name:"stale after image",image:true,changeAfterImage:true,wantCaptures:1,wantDiscard:1},
  {name:"cancel after image",image:true,cancelCapture:true,wantCaptures:1,wantDiscard:1},
  {name:"capture failed",image:true,captureFail:true,wantCaptures:1},
 }{
  t.Run(tc.name,func(t *testing.T){
   ctx,cancel:=context.WithCancel(context.Background());defer cancel()
   samples,captures,discards:=0,0,0
   d:=sceneDependencies{
    frontmost:func()int32{samples++;if tc.changeAfterAX&&samples>=2||tc.changeAfterImage&&samples>=3{return 43};return 42},
    structure:func(_ context.Context,pid int32)(uiStructure,error){
     if pid!=42{t.Fatal(pid)}
     if tc.axFail{return uiStructure{},errors.New("AX blocked")}
     return uiStructure{Roles:[9]int{0,0,0,0,0,0,0,1,0},Visited:1,Tree:[]uiNode{{-1,7,"AXWindow",0,true}}},nil
    },
    capture:func(context.Context)object{
     captures++
     if tc.cancelCapture{cancel()}
     if tc.captureFail{return failure(errors.New("screen denied"))}
     return ok(object{"id":"fixture","status":"preview_ready","data":"must not escape"})
    },
    discard:func(id string){if id!="fixture"{t.Fatal(id)};discards++},
   }
   r:=observeScreenScene(ctx,tc.image,d)
   if r["ok"]!=tc.wantOK||captures!=tc.wantCaptures||discards!=tc.wantDiscard{t.Fatal(r,captures,discards)}
   if tc.wantOK{
    if r["status"]!="scene_observed"||r["data"]!=nil{t.Fatal(r)}
    if tc.image&&r["preview_id"]!="fixture"{t.Fatal(r)}
    if !tc.image&&r["preview_id"]!=nil{t.Fatal(r)}
    semantic,ok:=r["semantic"].(object)
    if !ok||semantic["ok"]==tc.axFail{t.Fatal(r)}
   }
  })
 }
}

func TestDiscardSceneImageDoesNotRemoveNewerPreview(t *testing.T){
 s:=&screenStore{imageID:"new",image:[]byte{1,2,3},imageUntil:time.Now().Add(time.Minute)}
 s.discardSceneImage("old")
 if s.imageID!="new"||len(s.image)!=3{t.Fatal("new preview deleted")}
 s.discardSceneImage("new")
 if s.imageID!=""||len(s.image)!=0||!s.imageUntil.IsZero(){t.Fatal("old preview retained")}
}
