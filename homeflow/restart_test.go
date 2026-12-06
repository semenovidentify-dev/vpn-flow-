package main
import (
 "context"
 "errors"
 "net/http/httptest"
 "strings"
 "sync/atomic"
 "testing"
 "time"
)
func TestRestartRoute(t *testing.T){
 for _,fail:=range []bool{false,true}{
  var calls atomic.Int32
  done:=make(chan struct{},2)
  h:=handlerWithAlarms("127.0.0.1:1234","token","",func(context.Context,string)error{return nil},func(){done<-struct{}{}},nil,func()error{calls.Add(1);if fail{return errors.New("supervisor failed")};return nil})
  post:=func(token string)*httptest.ResponseRecorder{
   r:=httptest.NewRequest("POST","http://127.0.0.1:1234/restart",strings.NewReader("{}"));r.Header.Set("Origin","http://127.0.0.1:1234");r.Header.Set("X-Home-Flow",token)
   w:=httptest.NewRecorder();h.ServeHTTP(w,r);return w
  }
  if w:=post("bad");w.Code!=403||calls.Load()!=0{t.Fatal("auth bypass")}
  w:=post("token")
  if calls.Load()!=1{t.Fatal("supervisor not called")}
  if fail{if !strings.Contains(w.Body.String(),"supervisor failed"){t.Fatal(w.Body.String())};select{case <-done:t.Fatal("exit on failure");case <-time.After(30*time.Millisecond):};continue}
  if !strings.Contains(w.Body.String(),"restart_scheduled")||!w.Flushed{t.Fatal("no flushed restart acknowledgement")}
  select{case <-done:case <-time.After(time.Second):t.Fatal("exit not scheduled")}
  w=post("token");if calls.Load()!=1||!strings.Contains(w.Body.String(),"уже выполняется"){t.Fatal("duplicate restart")}
 }
}
