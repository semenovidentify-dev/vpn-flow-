package main

import (
 "context"
 "net/http/httptest"
 "strings"
 "sync/atomic"
 "testing"
 "time"
)

func TestStrictScreenRequestID(t *testing.T){
 id:=strings.Repeat("a",32)
 for _,input:=range []string{
  "{}", "null", "[]", "{\"id\":null}", "{\"id\":123}",
  "{\"ID\":\""+id+"\"}", "{\"id\":\""+id+"\",\"id\":\""+id+"\"}",
  "{\"id\":\""+id+"\"}{}", "{\"id\":\""+id+"\",\"extra\":1}",
  "{\"id\":\"A"+id[1:]+"\"}", "{\"id\":\""+id+"0\"}",
 }{
  if _,err:=decodeScreenRequestID(strings.NewReader(input));err==nil{t.Fatal(input)}
 }
 if got,err:=decodeScreenRequestID(strings.NewReader("{\"id\":\""+id+"\"}\n"));err!=nil||got!=id{t.Fatal(got,err)}
}

func TestScreenDiscardExactID(t *testing.T){
 s:=newScreenActionFixture()
 p:=s.prepare("fixture","1")
 id,exists:=p["id"].(string);if !exists{t.Fatal(p)}
 s.imageID="image";s.image=[]byte{1,2,3};s.imageUntil=time.Now().Add(time.Minute)
 if s.discard("stale")["ok"]!=false||s.proposalView(id)["ok"]!=true{t.Fatal("stale discard affected proposal")}
 if s.discard(id)["ok"]!=true||s.proposalView(id)["ok"]!=false{t.Fatal("proposal remained usable")}
 if s.imageID!="image"||len(s.image)!=3{t.Fatal("unrelated preview was discarded")}
 if s.discard("image")["ok"]!=true||s.imagePreview("image",false)["ok"]!=false{t.Fatal("preview not discarded")}
 if s.discard("image")["ok"]!=false{t.Fatal("replay claimed success")}
}

func TestSceneDiscardAfterViewing(t *testing.T){
 s:=&screenStore{}
 var releases atomic.Int32
 identity:=sceneActionIdentity{"Fixture","com.example.fixture","Window"}
 b:=sceneWindowBinding{
  matches:func(context.Context)bool{return true},
  sameTarget:func(context.Context,int)bool{return true},
  read:func(context.Context)(uiStructure,error){return selectionFixture("Play"),nil},
  describe:func(context.Context)(sceneActionIdentity,error){return identity,nil},
  press:func(context.Context,sceneTarget,sceneActionIdentity)(string,error){t.Fatal("revoked action dispatched");return "",nil},
  release:func(){releases.Add(1)},
 }
 scene:=s.storeSceneLease(42,b,uiStructureResult(selectionFixture("Play")))
 p:=s.selectSceneMode(context.Background(),scene,"1",func()int32{return 42},true)
 id,exists:=p["id"].(string);if !exists{t.Fatal(p)}
 defer s.clearSceneLease()
 if s.proposalView(id)["ok"]!=true{t.Fatal("proposal unavailable")}
 if s.discard(scene)["ok"]!=false||releases.Load()!=0{t.Fatal("old ID revoked new proposal")}
 if s.discard(id)["ok"]!=true||releases.Load()!=1{t.Fatal("not revoked")}
 if s.pressScene(context.Background(),id,nil)["ok"]!=false{t.Fatal("revoked press accepted")}
}

func TestScreenDiscardEndpointAuth(t *testing.T){
 h:=handler("127.0.0.1:1234","token","fake",func(context.Context,string)error{return nil},func(){})
 for _,token:=range []string{"bad","token"}{
  req:=httptest.NewRequest("POST","http://127.0.0.1:1234/screen_discard",strings.NewReader("{\"id\":\""+strings.Repeat("a",32)+"\"}"))
  req.Header.Set("Origin","http://127.0.0.1:1234");req.Header.Set("X-Home-Flow",token)
  w:=httptest.NewRecorder();h.ServeHTTP(w,req)
  if token=="bad"{if w.Code!=403{t.Fatal(w.Code)};continue}
  if w.Code!=200||!strings.Contains(w.Body.String(),"\"ok\":false"){t.Fatal(w.Code,w.Body.String())}
 }
}
