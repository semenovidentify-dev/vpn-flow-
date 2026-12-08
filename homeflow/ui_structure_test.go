package main

import (
    "context"
    "testing"
)

func TestUIStructureResult(t *testing.T) {
    valid:=uiStructure{Roles:[9]int{2,1,1,0,0,0,0,1,0},Visited:5,Tree:[]uiNode{{-1,7,"AXWindow",0,true},{0,0,"AXButton",1,true},{0,1,"AXTextField",0,false},{0,2,"AXCheckBox",1,true},{0,0,"AXButton",1,true}}}
    r:=uiStructureResult(valid)
    if r["ok"]!=true || r["status"]!="ui_structure_read" || r["partial"]!=false || r["nodes"]!=5 {t.Fatal(r)}
    roles,ok:=r["roles"].(object)
    if !ok||roles["buttons"]!=2||roles["text_fields"]!=1||len(roles)!=9{t.Fatal(r)}
    valid.Partial=true
    if r:=uiStructureResult(valid);r["ok"]!=true||r["partial"]!=true {t.Fatal(r)}
    for _,bad:=range []uiStructure{
        {},
        {Visited:97,Roles:[9]int{97}},
        {Visited:1,Roles:[9]int{-1,2}},
        {Visited:4,Roles:[9]int{3}},
        {Visited:3,Roles:[9]int{4}},
    } {
        if r:=uiStructureResult(bad);r["ok"]!=false {t.Fatal("invalid counters",r)}
    }
}

func TestUIStructureReadRejectsStaleAndCancelled(t *testing.T) {
    valid:=uiStructure{Roles:[9]int{0,0,0,0,0,0,0,1,0},Visited:1,Tree:[]uiNode{{-1,7,"AXWindow",0,true}}}
    calls:=0
    read:=func(_ context.Context,pid int32)(uiStructure,error){
        calls++
        if pid!=42 {t.Fatalf("unexpected PID %d",pid)}
        return valid,nil
    }
    ctx,cancel:=context.WithCancel(context.Background())
    cancel()
    if r:=readUIStructure(ctx,func()int32{return 42},read);r["ok"]!=false||calls!=0{t.Fatal(r,calls)}
    if r:=readUIStructure(context.Background(),func()int32{return 0},read);r["ok"]!=false||calls!=0{t.Fatal(r,calls)}
    n:=0
    changing:=func()int32{n++;if n==1{return 42};return 43}
    if r:=readUIStructure(context.Background(),changing,read);r["ok"]!=false||calls!=1{t.Fatal(r,calls)}
    if r:=readUIStructure(context.Background(),func()int32{return 42},read);r["ok"]!=true||calls!=2{t.Fatal(r,calls)}
    ctx,cancel=context.WithCancel(context.Background())
    if r:=readUIStructure(ctx,func()int32{return 42},func(_ context.Context,_ int32)(uiStructure,error){
        cancel()
        return valid,nil
    });r["ok"]!=false{t.Fatal(r)}
}

func TestUIStructureGenericTree(t *testing.T) {
    s:=uiStructure{Roles:[9]int{0,0,0,0,0,0,0,1,1},Visited:2,Tree:[]uiNode{
        {-1,7,"AXWindow",0,true},{0,8,"AXCustomControl",3,true},
    }}
    r:=uiStructureResult(s)
    if r["ok"]!=true{t.Fatal(r)}
    tree:=r["tree"].([]object)
    if tree[1]["role"]!="AXCustomControl"||tree[1]["parent"]!=0{t.Fatal(tree)}
    actions:=tree[1]["actions"].([]string)
    if len(actions)!=2||actions[0]!="press"||actions[1]!="increment"{t.Fatal(actions)}
    for _,bad:=range []uiNode{
        {1,8,"AXCustomControl",3,true},
        {-1,8,"AXCustomControl",3,true},
        {0,8,"not a role",3,true},
        {0,8,"AXButton",128,true},
        {0,8,"AXButton",1,false},
        {0,9,"AXButton",1,true},
        {0,0,"AXButton",1,true},
    } {
        s.Tree[1]=bad
        if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal("invalid node accepted",bad,r)}
    }
    s.Tree=nil
    if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal(r)}
}

func TestUIControlDetails(t *testing.T) {
    s:=uiStructure{
        Roles:[9]int{2,1,0,0,0,0,0,1,0},
        Visited:4,
        Tree:[]uiNode{
            {-1,7,"AXWindow",64,true},
            {0,0,"AXButton",1,true},
            {0,0,"AXButton",1,true},
            {0,1,"AXTextField",1,true},
        },
        Details:[]uiNodeDetails{
            {0,"Private window title"},
            {2,"Воспроизвести"},
            {1,"Следующий"},
            {2,"Private editable value"},
        },
    }
    r:=uiStructureResult(s)
    if r["ok"]!=true{t.Fatal(r)}
    tree:=r["tree"].([]object)
    if tree[1]["label"]!="Воспроизвести"||tree[1]["enabled"]!="enabled"||
       tree[2]["label"]!="Следующий"||tree[2]["enabled"]!="disabled"||
       tree[0]["label"]!=nil||tree[0]["enabled"]!="unknown"||tree[3]["label"]!=nil{t.Fatal(tree)}
    for _,bad:=range []string{""," ","bad\x00label","bad\nlabel","bad\u202elabel","\xff"} {
        s.Details[1].Label=bad
        r:=uiStructureResult(s)
        if r["ok"]!=true||r["tree"].([]object)[1]["label"]!=nil{t.Fatal(bad,r)}
    }
    s.Details[1].Label="Play"
    s.Details[1].Enabled=3
    if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal(r)}
    s.Details[1].Enabled=2
    s.Tree[1].ActionsKnown=false
    s.Tree[1].Actions=0
    if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal(r)}
    s.Tree[1].ActionsKnown=true
    s.Tree[1].Actions=1
    s.Details=s.Details[:3]
    if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal(r)}
    s.Details=nil
    if r:=uiStructureResult(s);r["ok"]!=true||r["tree"].([]object)[1]["enabled"]!="unknown"{t.Fatal(r)}
}

func TestUIControlLabelLimits(t *testing.T) {
    if !validUIControlLabel("AXButton","Открыть")||!validUIControlLabel("AXMenuItem","Open")||
       validUIControlLabel("AXTextField","secret")||validUIControlLabel("AXWindow","title") {
        t.Fatal("role filtering")
    }
    long:=make([]byte,129)
    for i:=range long{long[i]='a'}
    if validUIControlLabel("AXButton",string(long)){t.Fatal("overlong label accepted")}
    if !validUIControlLabel("AXButton",string(long[:128])){t.Fatal("valid boundary rejected")}
}

func TestUIStructureBudgetAndRoot(t *testing.T){
 s:=uiStructure{Roles:[9]int{0,0,0,0,0,0,0,1,0},Visited:1,Tree:[]uiNode{{-1,7,"AXWindow",0,true}},Partial:true,BudgetLimited:true}
 if r:=uiStructureResult(s);r["ok"]!=true||r["budget_limited"]!=true||r["partial"]!=true{t.Fatal(r)}
 s.Partial=false
 if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal("budget flag without partial",r)}
 s.Partial=true
 s.Tree[0].Role="AXGroup"
 if r:=uiStructureResult(s);r["ok"]!=false{t.Fatal("non-window root accepted",r)}
}
