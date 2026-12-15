package main

import(
 "context"
 "encoding/json"
 "fmt"
 "net"
 "net/http"
 "net/http/httptest"
 "strings"
 "testing"
 "testing/fstest"
 "time"

 "homeflow/internal/musicflow"
)

func TestUnifiedMusic(t *testing.T){
 pair:=strings.Repeat("a",32);adapter:=strings.Repeat("b",48)
 svc:=musicflow.NewService(pair,adapter,fstest.MapFS{"remote.html":{Data:[]byte("REMOTE")}})
 core:=&homeCore{music:svc,stateDir:t.TempDir(),modules:[]localModule{musicModule{svc}}}
 const host="127.0.0.1:8766"
 const phone="192.168.10.2:8766"
 _,subnet,_:=net.ParseCIDR("192.168.10.0/24")
 local:=core.loopback(host,handlerWithCore(core,host,"voice-key","private-marker",nativeCommand,func(){},nil))
 lan:=svc.Handler(phone,subnet)
 call:=func(h http.Handler,method,path,body string,remote bool,auth,origin string)*httptest.ResponseRecorder{
  target:=host;if remote{target=phone}
  r:=httptest.NewRequest(method,"http://"+target+path,strings.NewReader(body));r.URL.Scheme="";r.URL.Host=""
  r.RemoteAddr="127.0.0.1:1234";if remote{r.RemoteAddr="192.168.10.22:1234"}
  r.Header.Set("Authorization","Bearer "+auth);r.Header.Set("Content-Type","application/json")
  r.Header.Set("X-Home-Flow","voice-key");r.Header.Set("Origin",origin);r.Header.Set("X-Forwarded-For","127.0.0.1")
  w:=httptest.NewRecorder();h.ServeHTTP(w,r);return w
 }
 data:=func(w *httptest.ResponseRecorder)map[string]any{t.Helper();var x map[string]any;if w.Code!=200||json.Unmarshal(w.Body.Bytes(),&x)!=nil{t.Fatalf("HTTP %d: %s",w.Code,w.Body.String())};return x}
 for _,p:=range []string{"/tool","/exit","/permissions_verify","/api/poll","/api/ack","/screen_preview","/gemini_save","/restart","/music/../tool","/api/%70oll"}{
  w:=call(lan,"POST",p,"{}",true,pair,"http://"+phone);if w.Code<400||strings.Contains(w.Body.String(),"private-marker"){t.Fatal(p,w.Code)}
 }
 if w:=call(lan,"GET","/","",true,"","");w.Code!=200||w.Body.String()!="REMOTE"{t.Fatal("LAN root",w.Code)}
 if w:=call(local,"GET","/","",false,"","");w.Code!=200||!strings.Contains(w.Body.String(),"private-marker"){t.Fatal("voice root",w.Code)}
 if w:=call(lan,"POST","/api/command","{}",true,"voice-key","http://"+phone);w.Code!=401{t.Fatal("separate keys",w.Code)}
 if w:=call(lan,"POST","/api/command","{}",true,pair,"https://outside.invalid");w.Code!=403{t.Fatal("origin",w.Code)}
 const ext="chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
 poll:=func()map[string]any{return data(call(local,"POST","/api/poll",`{"state":{"connected":true,"playing":true,"track":{"id":"1","title":"A"}}}`,false,pair,ext))}
 if poll()["command"]!=nil{t.Fatal("unexpected startup command")}
 finished:=make(chan *httptest.ResponseRecorder,1)
 go func(){finished<-call(local,"POST","/tool",`{"name":"music","args":{"action":"pause"}}`,false,"","http://"+host)}()
 var cmd map[string]any
 deadline:=time.Now().Add(2*time.Second)
 for cmd==nil&&time.Now().Before(deadline){cmd,_=poll()["command"].(map[string]any);if cmd==nil{time.Sleep(time.Millisecond)}}
 if cmd==nil||cmd["action"]!="pause"{t.Fatal("voice command",cmd)}
 if poll()["command"]!=nil{t.Fatal("redelivered unacknowledged command")}
 ack:=fmt.Sprintf(`{"id":%q,"ok":true,"state":{"playing":false,"track":{"id":"1","title":"A"}}}`,cmd["id"])
 data(call(local,"POST","/api/ack",ack,false,pair,ext))
 if data(<-finished)["ok"]!=true{t.Fatal("voice readback")}
 if w:=call(local,"POST","/api/ack",ack,false,pair,ext);w.Code!=409{t.Fatal("stale ack",w.Code)}
 id:=data(call(lan,"POST","/api/command",`{"action":"next"}`,true,pair,"http://"+phone))["id"].(string)
 next:=poll()["command"].(map[string]any);if next["id"]!=id{t.Fatal("Android command identity")}
 data(call(local,"POST","/api/poll",`{"state":{"connected":false}}`,false,pair,ext))
 if poll()["command"]!=nil{t.Fatal("replayed after reconnect")}
 if v:=svc.Player.Status(context.Background(),id);v.Result==nil||v.Result.OK{t.Fatal("lost ACK reported success")}
}

func TestFavoritesRefreshWithAndWithoutCursor(t *testing.T){
 ch:=musicflow.New(true)
 for _,value:=range []string{"null",`{"revision":"r1"}`,`{"revision":"r1","cursor":null}`,`{"revision":"r1","cursor":"p50"}`}{
  state:=musicflow.State{"connected":json.RawMessage("true")}
  _,err:=ch.Poll(state);if err!=nil{t.Fatal(err)}
  id,err:=ch.Submit("refresh_favorites",json.RawMessage(value));if err!=nil{t.Fatal(err)}
  cmd,err:=ch.Poll(state);if err!=nil||cmd==nil||cmd.ID!=id{t.Fatal("poll",err)}
  if err=ch.Ack(id,true,"",state);err!=nil{t.Fatal(err)}
 }
}
