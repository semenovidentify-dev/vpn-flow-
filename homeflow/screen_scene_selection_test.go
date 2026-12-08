package main

import (
 "context"
 "sync/atomic"
 "testing"
 "time"
)

func selectionFixture(label string)uiStructure{
 return uiStructure{
  Roles:[9]int{1,0,0,0,0,0,0,1,0},Visited:2,
  Tree:[]uiNode{{-1,7,"AXWindow",0,true},{0,0,"AXButton",1,true}},
  Details:[]uiNodeDetails{{0,""},{2,label}},
 }
}

func TestSceneSelectionLease(t *testing.T){
 for _,tc:=range []struct{name,label string;pid int32;expired,stale,replaced bool;wantOK bool}{
  {"same control","Play",42,false,false,false,true},
  {"changed label","Next",42,false,false,false,false},
  {"changed app","Play",43,false,false,false,false},
  {"changed window","Play",42,false,true,false,false},
  {"same label and ordinal replaced AX element","Play",42,false,false,true,false},
  {"expired","Play",42,true,false,false,false},
 }{
  t.Run(tc.name,func(t *testing.T){
   s:=&screenStore{}
   var releases atomic.Int32
   b:=sceneWindowBinding{
    matches:func(context.Context)bool{return !tc.stale},
    sameTarget:func(_ context.Context,id int)bool{return id==1&&!tc.replaced},
    read:func(context.Context)(uiStructure,error){return selectionFixture(tc.label),nil},
    release:func(){releases.Add(1)},
   }
   id:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")))
   if id==""{t.Fatal("lease not created")}
   defer s.clearSceneLease()
   if tc.expired{s.mu.Lock();s.sceneLease.until=time.Now().Add(-time.Second);s.mu.Unlock()}
   got:=s.selectSceneWith(context.Background(),id,"1",func()int32{return tc.pid})
   if got["ok"]!=tc.wantOK{t.Fatal(got)}
   if tc.wantOK&&(got["status"]!="scene_target_verified"||got["label"]!="Play"||got["action_executed"]!=false||got["native_identity_verified"]!=true){t.Fatal(got)}
   if r:=s.selectSceneWith(context.Background(),id,"1",func()int32{return 42});r["ok"]!=false{t.Fatal("replayed scene",r)}
   if releases.Load()!=1{t.Fatal("lease release count",releases.Load())}
  })
 }
}

func TestSceneLeaseInvalidation(t *testing.T){
 s:=&screenStore{}
 var releases atomic.Int32
 b:=sceneWindowBinding{matches:func(context.Context)bool{return true},
  sameTarget:func(context.Context,int)bool{return true},
  read:func(context.Context)(uiStructure,error){return selectionFixture("Play"),nil},
  release:func(){releases.Add(1)}}
 first:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")))
 second:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")))
 if first==""||second==""||first==second||releases.Load()!=1{t.Fatal(first,second,releases.Load())}
 if r:=s.selectSceneWith(context.Background(),first,"1",func()int32{return 42});r["ok"]!=false{t.Fatal(r)}
 if releases.Load()!=1{t.Fatal("stale ID invalidated fresh lease")}
 s.invalidateControls()
 if releases.Load()!=2{t.Fatal(releases.Load())}
 s.clearSceneLease()
 if releases.Load()!=2{t.Fatal("double release")}
}

func TestSceneObservationTransfersBindingOnce(t *testing.T){
 s:=&screenStore{}
 var releases atomic.Int32
 d:=sceneDependencies{
  frontmost:func()int32{return 42},
  windowGuard:func(context.Context,int32)(sceneWindowBinding,error){
   return sceneWindowBinding{
    matches:func(context.Context)bool{return true},
    sameTarget:func(_ context.Context,id int)bool{return id==1},
    read:func(context.Context)(uiStructure,error){return selectionFixture("Play"),nil},
    release:func(){releases.Add(1)},
   },nil
  },
  publish:s.storeSceneLease,
 }
 r:=observeScreenScene(context.Background(),false,d)
 id,hasID:=r["scene_id"].(string)
 if r["ok"]!=true||!hasID||id==""||releases.Load()!=0{t.Fatal(r,releases.Load())}
 defer s.clearSceneLease()
 if r:=s.selectSceneWith(context.Background(),id,"01",func()int32{return 42});r["ok"]!=false{t.Fatal(r)}
 if releases.Load()!=0{t.Fatal("malformed request consumed binding")}
 if r:=s.selectSceneWith(context.Background(),id,"1",func()int32{return 42});r["ok"]!=true{t.Fatal(r)}
 if releases.Load()!=1{t.Fatal(releases.Load())}
}

func TestSceneLeaseRequiresNativeIdentityCheck(t *testing.T){
 s:=&screenStore{}
 b:=sceneWindowBinding{
  matches:func(context.Context)bool{return true},
  read:func(context.Context)(uiStructure,error){return selectionFixture("Play"),nil},
  release:func(){},
 }
 if id:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")));id!=""{t.Fatal("unbound selection enabled",id)}
}
