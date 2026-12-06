//go:build darwin && cgo

package main

import "testing"

func TestNativePermissionAPIReadOnly(t *testing.T){
 ax,screen:=nativePermissionState()
 if (ax!="granted"&&ax!="denied")||(screen!="granted"&&screen!="denied"){t.Fatalf("invalid state: AX=%s screen=%s",ax,screen)}
 p,e:=directAPI();if e!=nil{t.Fatal(e)}
 if (ax=="granted")!=(p.trusted()!=0){t.Fatal("Apple SDK and direct AX trust disagree")}
 t.Logf("real current-process state via Apple SDK: AX=%s screen=%s; no prompts",ax,screen)
}
