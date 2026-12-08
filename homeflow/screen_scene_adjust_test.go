package main

import (
 "context"
 "testing"
)

func adjustmentFixture(mask uint32,enabled int)uiStructure{
 return uiStructure{
  Roles:[9]int{0,0,0,0,0,0,0,1,1},Visited:2,
  Tree:[]uiNode{{-1,7,"AXWindow",0,true},{0,8,"AXSlider",mask,true}},
  Details:[]uiNodeDetails{{0,""},{enabled,"Volume"}},
 }
}

func TestUIAdjustmentCandidates(t *testing.T){
 for _,tc:=range []struct{name string;mask uint32;enabled int;inc,dec bool}{
  {"both",6,2,true,true},
  {"increment only",2,2,true,false},
  {"decrement only",4,2,false,true},
  {"disabled",6,1,false,false},
  {"unknown",6,0,false,false},
  {"unsupported press",1,2,false,false},
 }{
  t.Run(tc.name,func(t *testing.T){
   semantic:=uiStructureResult(adjustmentFixture(tc.mask,tc.enabled))
   if semantic["ok"]!=true{t.Fatal(semantic)}
   if len(sceneTargets(semantic))!=0{t.Fatal("slider exposed as press")}
   for op,expected:=range map[string]bool{"increment":tc.inc,"decrement":tc.dec}{
    target,exists:=sceneTargetsForAction(semantic,op)[1]
    if exists!=expected||exists&&target.label!="Volume"{t.Fatal(op,target,exists)}
   }
   if len(sceneTargetsForAction(semantic,"set_value"))!=0{t.Fatal("arbitrary action")}
  })
 }
 tree:=[]object{
  {"id":0,"role":"AXSlider","label":"Volume","enabled":"enabled","actions_known":true,"actions":[]string{"increment"}},
  {"id":1,"role":"AXSlider","label":"Volume","enabled":"disabled","actions_known":true,"actions":[]string{"increment"}},
  {"id":2,"role":"AXButton","label":"Other","enabled":"enabled","actions_known":true,"actions":[]string{"increment"}},
  {"id":3,"role":"AXScrollBar","label":"Scroll","enabled":"enabled","actions_known":true,"actions":[]string{"increment","decrement"}},
 }
 candidates:=uiActionCandidates(tree,"increment")
 if len(candidates)!=1||candidates[0]!=3{t.Fatal(candidates)}
}

func TestSceneAdjustmentApproval(t *testing.T){
 for _,tc:=range []struct{op string;view,changed bool;wantOK bool}{
  {"increment",true,false,true},
  {"decrement",true,false,true},
  {"increment",false,false,false},
  {"decrement",true,true,false},
 }{
  t.Run(tc.op,func(t *testing.T){
   s:=&screenStore{}
   defer s.clearSceneLease()
   identity:=sceneActionIdentity{"Fixture","com.example.fixture","Window"}
   reads,adjustments,observed:=0,0,0
   b:=sceneWindowBinding{
    matches:func(context.Context)bool{return true},
    sameTarget:func(context.Context,int)bool{return true},
    read:func(context.Context)(uiStructure,error){
     reads++
     enabled:=2;if tc.changed&&reads>=2{enabled=1}
     return adjustmentFixture(6,enabled),nil
    },
    describe:func(context.Context)(sceneActionIdentity,error){return identity,nil},
    press:func(context.Context,sceneTarget,sceneActionIdentity)(string,error){t.Fatal("adjustment dispatched as press");return "",nil},
    adjust:func(_ context.Context,tgt sceneTarget,i sceneActionIdentity,op string)(string,error){
     adjustments++
     if tgt.role!="AXSlider"||tgt.id!=1||tgt.label!="Volume"||op!=tc.op||i!=identity{t.Fatal(tgt,op,i)}
     return "adjustment_accepted",nil
    },
    release:func(){},
   }
   id:=s.storeSceneLease(42,b,uiStructureResult(adjustmentFixture(6,2)))
   if id==""{t.Fatal("adjustment-only lease unavailable")}
   if s.selectSceneAction(context.Background(),id,"1",func()int32{return 42},true,"set_value")["ok"]!=false{t.Fatal("arbitrary operation")}
   p:=s.selectSceneAction(context.Background(),id,"1",func()int32{return 42},true,tc.op)
   proposal,hasID:=p["id"].(string)
   if p["ok"]!=true||!hasID||p["operation"]!=tc.op||adjustments!=0{t.Fatal(p,adjustments)}
   if tc.view{
    r:=s.proposalView(proposal)
    if r["ok"]!=true||r["operation"]!=tc.op{t.Fatal(r)}
   }
   r:=s.pressScene(context.Background(),proposal,func(_ context.Context,pid string)object{
    observed++
    if pid!="42"{t.Fatal(pid)}
    return failure(context.Canceled)
   })
   if r["ok"]!=tc.wantOK{t.Fatal(r)}
   if tc.wantOK{
    if r["status"]!="adjustment_accepted"||r["verification"]!="unconfirmed"||r["operation"]!=tc.op||adjustments!=1||observed!=1{t.Fatal(r,adjustments,observed)}
    if s.pressScene(context.Background(),proposal,nil)["ok"]!=false||adjustments!=1{t.Fatal("replayed adjustment")}
   }else if adjustments!=0||observed!=0{t.Fatal(adjustments,observed)}
  })
 }
}

func TestObservedAdjustmentNotMistakenForGoal(t *testing.T){
 for _,status:=range []string{"adjustment_accepted","adjustment_direction_observed","press_accepted"}{
  t.Run(status,func(t *testing.T){
   s:=&screenStore{};defer s.clearSceneLease()
   identity:=sceneActionIdentity{"Fixture","com.example.fixture","Window"}
   calls:=0
   binding:=sceneWindowBinding{
    matches:func(context.Context)bool{return true},
    sameTarget:func(context.Context,int)bool{return true},
    read:func(context.Context)(uiStructure,error){return adjustmentFixture(6,2),nil},
    describe:func(context.Context)(sceneActionIdentity,error){return identity,nil},
    adjust:func(context.Context,sceneTarget,sceneActionIdentity,string)(string,error){calls++;return status,nil},
    release:func(){},
   }
   scene:=s.storeSceneLease(42,binding,uiStructureResult(adjustmentFixture(6,2)))
   p:=s.selectSceneAction(context.Background(),scene,"1",func()int32{return 42},true,"increment")
   id,hasID:=p["id"].(string);if !hasID{t.Fatal(p)}
   if s.proposalView(id)["ok"]!=true{t.Fatal("not viewed")}
   r:=s.pressScene(context.Background(),id,nil)
   if calls!=1{t.Fatal(calls)}
   if status=="press_accepted"{if r["ok"]!=false{t.Fatal(r)};return}
   if r["ok"]!=true||r["verification"]!="unconfirmed"||r["status"]!="adjustment_accepted"{t.Fatal(r)}
   if (r["adjustment_direction_observed"]==true)!=(status=="adjustment_direction_observed"){t.Fatal(r)}
   if r["before"]!=nil||r["after"]!=nil||r["value"]!=nil{t.Fatal("raw numeric value escaped")}
  })
 }
}
