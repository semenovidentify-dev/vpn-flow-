//go:build darwin

package main

import "testing"

func TestNativePermissionAPIReadOnly(t *testing.T){
 p,e:=currentPermissionAPI()
 if e!=nil{t.Fatal(e)}
 if p.promptKey==0||p.trueValue==0{t.Fatal("missing CF symbols")}
 key,value:=p.promptKey,p.trueValue
 d:=p.dictCreate(0,&key,&value,1,0,0)
 if d==0{t.Fatal("cannot create AX options dictionary")}
 p.release(d)
 ax,screen:=nativePermissionState()
 if (ax!="granted"&&ax!="denied")||(screen!="granted"&&screen!="denied"){t.Fatalf("invalid state: AX=%s screen=%s",ax,screen)}
 t.Logf("real current-process state: AX=%s screen=%s; no permission prompts",ax,screen)
}
