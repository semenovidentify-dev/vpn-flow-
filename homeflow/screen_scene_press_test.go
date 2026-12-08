package main

import (
 "context"
 "errors"
 "testing"
)

func TestSceneNativePressConfirmation(t *testing.T){
 for _,tc:=range []struct{name string;view,changed,failPress bool;wantCalls int;wantOK bool}{
  {"approved",true,false,false,1,true},
  {"not viewed",false,false,false,0,false},
  {"replaced control",true,true,false,0,false},
  {"uncertain native result",true,false,true,1,false},
 }{
  t.Run(tc.name,func(t *testing.T){
   s:=&screenStore{}
   defer s.clearSceneLease()
   identity:=sceneActionIdentity{"Fixture","com.example.fixture","Fixture window"}
   reads,presses,releases:=0,0,0
   b:=sceneWindowBinding{
    matches:func(context.Context)bool{return true},
    sameTarget:func(context.Context,int)bool{return !(tc.changed&&reads>=2)},
    read:func(context.Context)(uiStructure,error){reads++;return selectionFixture("Play"),nil},
    describe:func(context.Context)(sceneActionIdentity,error){return identity,nil},
    press:func(_ context.Context,target sceneTarget,i sceneActionIdentity)(string,error){
     presses++
     if target.id!=1||target.label!="Play"||i!=identity{t.Fatal(target,i)}
     if tc.failPress{return "",errors.New("uncertain")}
     return "press_accepted",nil
    },
    release:func(){releases++},
   }
   sceneID:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")))
   proposal:=s.selectSceneMode(context.Background(),sceneID,"1",func()int32{return 42},true)
   id,hasID:=proposal["id"].(string)
   if proposal["ok"]!=true||!hasID||id==sceneID||presses!=0||releases!=0{t.Fatal(proposal,presses,releases)}
   if s.selectSceneWith(context.Background(),sceneID,"1",func()int32{return 42})["ok"]!=false{t.Fatal("old scene usable")}
   if tc.view{
    r:=s.proposalView(id)
    if r["ok"]!=true||r["window"]!="Fixture window"||r["label"]!="Play"{t.Fatal(r)}
   }
   result:=s.pressScene(context.Background(),id,nil)
   if result["ok"]!=tc.wantOK||presses!=tc.wantCalls{t.Fatal(result,presses)}
   if tc.view{
    if releases!=1{t.Fatal(releases)}
    if s.pressScene(context.Background(),id,nil)["ok"]!=false||presses!=tc.wantCalls{t.Fatal("replay")}
   }
  })
 }
}

func TestSceneActionProtectedIdentity(t *testing.T){
 for _,i:=range []sceneActionIdentity{
  {"Terminal","com.apple.Terminal","Window"},
  {"Preferences","com.apple.systempreferences","Window"},
  {"Chrome","com.google.Chrome","Home Flow"},
  {"Fixture","com.example.fixture",""},
  {"Fixture","com.example.fixture","bad\nwindow"},
 }{
  if validSceneActionIdentity(i){t.Fatal(i)}
 }
 if !validSceneActionIdentity(sceneActionIdentity{"Fixture","com.example.fixture","Window"}){t.Fatal("valid rejected")}
}
