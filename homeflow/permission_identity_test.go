package main

import (
 "context"
 "testing"
)

func TestPermissionBundleIdentity(t *testing.T){
 home:="/Users/test"
 good:=home+"/Applications/Home Flow.app"
 for _,tc:=range []struct{name,path,exe,bundle,running string;ready,want bool}{
  {"installed",good,good,"media.semenov.homeflow","media.semenov.homeflow",true,true},
  {"system Applications","/Applications/Home Flow.app","/Applications/Home Flow.app","media.semenov.homeflow","media.semenov.homeflow",true,true},
  {"Downloads copy",home+"/Downloads/Home Flow.app",home+"/Downloads/Home Flow.app","media.semenov.homeflow","media.semenov.homeflow",true,false},
  {"translocated","/private/var/folders/x/AppTranslocation/a/d/Home Flow.app","/private/var/folders/x/AppTranslocation/a/d/Home Flow.app","media.semenov.homeflow","media.semenov.homeflow",true,false},
  {"stale path",good,"/Applications/Home Flow.app","media.semenov.homeflow","media.semenov.homeflow",true,false},
  {"wrong identity",good,good,"other.app","media.semenov.homeflow",true,false},
  {"wrong running identity",good,good,"media.semenov.homeflow","other.app",true,false},
  {"startup",good,good,"media.semenov.homeflow","media.semenov.homeflow",false,false},
 }{
  t.Run(tc.name,func(t *testing.T){
   identity:=object{"bundle_path":tc.path,"bundle_id":tc.bundle,"running_bundle_id":tc.running,"appkit_ready":tc.ready}
   if got:=validatePermissionBundleIdentity(identity,tc.exe,home);(got==nil)!=tc.want{t.Fatal(got)}
  })
 }
}

func TestPermissionStepCancelledBeforeOpening(t *testing.T){
 ctx,cancel:=context.WithCancel(context.Background());cancel()
 a:=permissionActions{
  state:func()(string,string){t.Fatal("cancelled permission lookup");return "",""},
  copyPath:func(context.Context)bool{t.Fatal("cancelled clipboard");return false},
  open:func(context.Context,string)error{t.Fatal("cancelled settings");return nil},
  probe:func(context.Context,string)(string,error){t.Fatal("cancelled Apple Event");return "",nil},
 }
 if r:=permissionStepWith(ctx,"accessibility",a);r["ok"]!=false{t.Fatal(r)}
}
