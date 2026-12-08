package main
import (
 "context"
 "net/http/httptest"
 "strings"
 "testing"
)
func TestModule05RegistryValidation(t *testing.T){
 calls:=0
 r:=newModuleRegistry(moduleSkill{name:"fixture",permission:"none",args:[]string{"query"},run:func(_ context.Context,a map[string]string)object{calls++;return ok(object{"status":"confirmed"})}})
 for _,a:=range []map[string]string{{"shell":"bad"},{"query":"bad\x00"},{"query":strings.Repeat("x",4097)}}{
  v,found:=r.invoke(context.Background(),"fixture",a);if !found||v["ok"]!=false{t.Fatal(v,found)}
 }
 ctx,cancel:=context.WithCancel(context.Background());cancel()
 v,_:=r.invoke(ctx,"fixture",map[string]string{"query":"safe"});if v["ok"]!=false||calls!=0{t.Fatal(v,calls)}
 if _,found:=r.invoke(context.Background(),"unknown",nil);found{t.Fatal("unknown registered")}
 v,_=r.invoke(context.Background(),"fixture",map[string]string{"query":"safe"});if v["ok"]!=true||calls!=1{t.Fatal(v,calls)}
}
func TestModule05CapabilitiesAuth(t *testing.T){
 h:=handler("127.0.0.1:1234","token","fake",func(context.Context,string)error{return nil},func(){})
 for _,token:=range []string{"bad","token"}{
  req:=httptest.NewRequest("POST","http://127.0.0.1:1234/module_capabilities",strings.NewReader("{}"))
  req.Header.Set("Origin","http://127.0.0.1:1234");req.Header.Set("X-Home-Flow",token)
  w:=httptest.NewRecorder();h.ServeHTTP(w,req)
  if token=="bad"{if w.Code!=403{t.Fatal(w.Code)};continue}
  for _,want:=range []string{"\"modules_api\":1","\"window_api\":1","\"window_center\":true","\"window_tile\":true","\"screen_scene\":true","\"ui_sha256\":","\"file_search\"","\"screenshot\"","\"automation\":\"unchecked\""}{if w.Code!=200||!strings.Contains(w.Body.String(),want){t.Fatal(w.Code,w.Body.String())}}
  if strings.Contains(w.Body.String(),"fake"){t.Fatal("key leaked")}
 }
}
func TestModule05UnknownArgsCannotExecuteWorkstation(t *testing.T){
 s:=&workstationStore{}
 for _,a:=range []map[string]string{{"action":"screenshot","shell":"bad"},{"action":"shell"},{"action":"file_search","path":"/"}}{
  if r:=s.command(context.Background(),a);r["ok"]!=false{t.Fatal(r)}
 }
}
