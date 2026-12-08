package main

import (
    "context"
    "testing"
)

func TestUIStructureResult(t *testing.T) {
    valid:=uiStructure{Roles:[9]int{2,1,1,0,0,0,0,1,0},Visited:5}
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
    valid:=uiStructure{Roles:[9]int{1},Visited:1}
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
