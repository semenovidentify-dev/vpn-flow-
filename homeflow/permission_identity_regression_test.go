package main

import (
 "context"
 "errors"
 "strings"
 "testing"
)

func TestSettingsAvailableWithoutIdentity(t *testing.T) {
 for kind,pane:=range map[string]string{"accessibility":"Privacy_Accessibility","screen":"Privacy_ScreenCapture","automation_settings":"Privacy_Automation"}{
  t.Run(kind,func(t *testing.T){
   opened:=0
   deps:=permissionActions{
    state:func()(string,string){t.Fatal("unverified permission read");return "",""},
    copyPath:func(context.Context)bool{t.Fatal("unverified path copied");return false},
    open:func(_ context.Context,got string)error{opened++;if got!=pane{t.Fatalf("wrong pane: %q",got)};return nil},
    probe:func(context.Context,string)(string,error){t.Fatal("unexpected Apple Event");return "",nil},
   }
   result:=permissionStepWithIdentity(context.Background(),kind,deps,func()error{return errors.New("identity mismatch")})
   if result["ok"]!=true||result["status"]!="settings_opened"||opened!=1{t.Fatalf("pane not opened exactly once: %#v",result)}
   if !strings.Contains(result["message"].(string),"identity mismatch"){t.Fatalf("identity error was hidden: %#v",result)}
  })
 }
}
func TestUnknownIdentityNeverProbesAutomation(t *testing.T){
 for _,kind:=range []string{"chrome","chrome_js","system_events","unrecognised"}{
  t.Run(kind,func(t *testing.T){
   checks:=0
   result:=permissionStepWithIdentity(context.Background(),kind,permissionActions{},func()error{checks++;return errors.New("identity mismatch")})
   if result["ok"]==true{t.Fatalf("unexpected success: %#v",result)}
   if kind=="unrecognised"&&checks!=0{t.Fatal("invalid action attempted identity check")}
  })
 }
}
func TestSettingsOpenFailureAndCancellation(t *testing.T){
 calls:=0
 deps:=permissionActions{open:func(context.Context,string)error{calls++;return errors.New("open failed")}}
 invalid:=func()error{return errors.New("identity mismatch")}
 r:=permissionStepWithIdentity(context.Background(),"screen",deps,invalid)
 if r["ok"]==true||calls!=1{t.Fatalf("open failure claimed success: %#v",r)}
 ctx,cancel:=context.WithCancel(context.Background());cancel()
 r=permissionStepWithIdentity(ctx,"screen",deps,invalid)
 if r["ok"]==true||calls!=1{t.Fatalf("cancelled request opened settings: %#v",r)}
}
func TestVerifiedIdentityUsesNormalPermissionFlow(t *testing.T){
 copied,opened:=0,0
 deps:=permissionActions{
  state:func()(string,string){return "granted","denied"},
  copyPath:func(context.Context)bool{copied++;return true},
  open:func(_ context.Context,pane string)error{opened++;if pane!="Privacy_ScreenCapture"{t.Fatal(pane)};return nil},
 }
 valid:=func()error{return nil}
 r:=permissionStepWithIdentity(context.Background(),"screen",deps,valid)
 if r["status"]!="requested"||r["ok"]!=true||copied!=1||opened!=1{t.Fatalf("normal onboarding broken: %#v",r)}
 r=permissionStepWithIdentity(context.Background(),"accessibility",deps,valid)
 if r["status"]!="granted"||copied!=1||opened!=1{t.Fatalf("already granted flow broken: %#v",r)}
}
func TestPermissionIdentityReason(t *testing.T){
 const path="/Users/test/Applications/Home Flow.app"
 base:=func()object{return object{"bundle_path":path,"appkit_ready":true,"bundle_id":"media.semenov.homeflow","running_bundle_id":"media.semenov.homeflow"}}
 if err:=validatePermissionBundleIdentity(base(),path,"/Users/test");err!=nil{t.Fatal(err)}
 for _,c:=range []struct{key string;value any;reason string}{
  {"appkit_ready",false,"AppKit"},
  {"bundle_id","wrong","идентификатор пакета"},
  {"running_bundle_id","","LaunchServices"},
  {"bundle_path","/tmp/Home Flow.app","различаются"},
  {"bundle_path","/tmp/AppTranslocation/Home Flow.app","AppTranslocation"},
 } {
  id:=base();id[c.key]=c.value
  err:=validatePermissionBundleIdentity(id,path,"/Users/test")
  if err==nil||!strings.Contains(err.Error(),c.reason){t.Fatalf("%s: wrong reason %v",c.key,err)}
 }
}
