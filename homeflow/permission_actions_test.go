package main
import (
 "context"
 "errors"
 "reflect"
 "testing"
)
func TestPermissionOneExplicitAction(t *testing.T){
 ctx:=context.Background()
 for _,tc:=range []struct{kind,ax,screen string;want []string;status string}{
 {"accessibility","denied","denied",[]string{"state","copy","open:Privacy_Accessibility"},"requested"},
 {"screen","denied","denied",[]string{"state","copy","open:Privacy_ScreenCapture"},"requested"},
 {"accessibility","granted","denied",[]string{"state"},"granted"},
 {"screen","denied","granted",[]string{"state"},"granted"},
 {"automation_settings","denied","denied",[]string{"open:Privacy_Automation"},"requested"},
 {"system_events","denied","denied",[]string{"probe:system_events"},"pending"},
 {"chrome_js","denied","denied",[]string{"probe:chrome"},"pending"},
 }{
 t.Run(tc.kind+"-"+tc.ax+"-"+tc.screen,func(t *testing.T){
  var calls []string
  a:=permissionActions{
   state:func()(string,string){calls=append(calls,"state");return tc.ax,tc.screen},
   copyPath:func(context.Context)bool{calls=append(calls,"copy");return true},
   open:func(_ context.Context,s string)error{calls=append(calls,"open:"+s);return nil},
   probe:func(_ context.Context,s string)(string,error){switch s{case axProbe:calls=append(calls,"probe:system_events");case chromeProbe:calls=append(calls,"probe:chrome");default:t.Fatal("unexpected second probe")};return "",errors.New("denied (-1743)")},
  }
  r:=permissionStepWith(ctx,tc.kind,a)
  if r["status"]!=tc.status||!reflect.DeepEqual(calls,tc.want){t.Fatalf("status=%v calls=%v want=%v",r,calls,tc.want)}
 })
 }
}
