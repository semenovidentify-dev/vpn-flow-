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
  guardFail,windowChangeAfterAX,windowChangeAfterImage,rootMismatch bool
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
  {name:"same PID new window before capture",image:true,windowChangeAfterAX:true},
  {name:"same PID new window after capture",image:true,windowChangeAfterImage:true,wantCaptures:1,wantDiscard:1},
  {name:"no binding no semantic observation",guardFail:true},
  {name:"ABA root mismatch despite same PID and outer guard",image:true,rootMismatch:true},
  {name:"unbound visual only",image:true,guardFail:true,wantOK:true,wantCaptures:1},
 }{
  t.Run(tc.name,func(t *testing.T){
   ctx,cancel:=context.WithCancel(context.Background());defer cancel()
   samples,captures,discards,checks,releases,reads:=0,0,0,0,0,0
   d:=sceneDependencies{
    frontmost:func()int32{samples++;if tc.changeAfterAX&&samples>=3||tc.changeAfterImage&&samples>=4{return 43};return 42},
    windowGuard:func(_ context.Context,pid int32)(sceneWindowBinding,error){
     if pid!=42{t.Fatal(pid)}
     if tc.guardFail{return sceneWindowBinding{},errors.New("no AX window")}
     return sceneWindowBinding{
      matches:func(context.Context)bool{checks++;return !(tc.windowChangeAfterAX&&checks>=2||tc.windowChangeAfterImage&&checks>=3)},
      release:func(){releases++},
      read:func(context.Context)(uiStructure,error){
       reads++
       if tc.rootMismatch{return uiStructure{},errSceneWindowChanged}
       if tc.axFail{return uiStructure{},errors.New("AX blocked")}
       return uiStructure{Roles:[9]int{0,0,0,0,0,0,0,1,0},Visited:1,Tree:[]uiNode{{-1,7,"AXWindow",0,true}}},nil
      },
     },nil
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
   if tc.guardFail{if reads!=0||releases!=0{t.Fatal(reads,releases)}}else if releases!=1{t.Fatal("AX guard not released",releases)}
   if tc.wantOK{
    if r["status"]!="scene_observed"||r["data"]!=nil{t.Fatal(r)}
    if tc.image&&r["preview_id"]!="fixture"{t.Fatal(r)}
    if !tc.image&&r["preview_id"]!=nil{t.Fatal(r)}
    semantic,ok:=r["semantic"].(object)
    if !ok||semantic["ok"]!=( !tc.axFail&&!tc.guardFail )||r["window_bound"]!=(!tc.guardFail){t.Fatal(r)}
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

func TestIncompleteSceneBindingCannotRead(t *testing.T){
 released:=0
 d:=sceneDependencies{
  frontmost:func()int32{return 42},
  windowGuard:func(context.Context,int32)(sceneWindowBinding,error){
   return sceneWindowBinding{matches:func(context.Context)bool{t.Fatal("incomplete binding used");return true},release:func(){released++}},nil
  },
  capture:func(context.Context)object{t.Fatal("unexpected capture");return nil},
 }
 if r:=observeScreenScene(context.Background(),false,d);r["ok"]!=false||released!=1{t.Fatal(r,released)}
}
