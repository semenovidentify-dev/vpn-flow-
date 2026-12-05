package main
import("bytes";"encoding/json";"fmt";"net/http";"net/http/httptest";"strings";"testing")
type fakeConnectionVault struct{values map[string][]byte}
func(v *fakeConnectionVault)Load(k string)([]byte,error){b:=v.values[k];if b==nil{return nil,errNoConnection};return bytes.Clone(b),nil}
func(v *fakeConnectionVault)Save(k string,b []byte)error{v.values[k]=bytes.Clone(b);return nil}
func(v *fakeConnectionVault)Delete(k string)error{delete(v.values,k);return nil}
func TestConnectionPersistence(t *testing.T){
 // Deliberately fabricated, used only by the local HTTP mock.
 token:="100000000:"+strings.Repeat("x",35)
 const chat="-1001234567890"
 remote:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
 switch r.URL.Path {
 case "/bot"+token+"/getMe":fmt.Fprint(w,`{"ok":true,"result":{"id":100000000,"is_bot":true,"username":"test_sales_bot"}}`)
 case "/bot"+token+"/getChat":fmt.Fprint(w,`{"ok":true,"result":{"id":-1001234567890,"title":"Test group","type":"supergroup","permissions":{"can_send_messages":true}}}`)
 case "/bot"+token+"/getChatMember":fmt.Fprint(w,`{"ok":true,"result":{"user":{"id":100000000},"status":"member"}}`)
 default:t.Error("unexpected mock operation");w.WriteHeader(404)
 }}));defer remote.Close()
 vault:=&fakeConnectionVault{values:map[string][]byte{}}
 dir:=t.TempDir()
 app:=func()*App{return &App{dir:dir,key:"test-key",host:"127.0.0.1:8888",telegramTestBase:remote.URL,connectionTestVault:vault}}
 call:=func(a *App,key,body string)*httptest.ResponseRecorder{r:=httptest.NewRequest("POST","http://"+a.host+"/api/connection",strings.NewReader(body));r.Header.Set("X-Flow-Key",key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w}
 a:=app()
 if w:=call(a,"",`{"action":"restore"}`);w.Code!=403{t.Fatal(w.Code)}
 if w:=call(a,"test-key",`{"action":"restore"}`);w.Code!=404{t.Fatal(w.Code)}
 body:=fmt.Sprintf(`{"action":"save","token":%q,"chat":%q}`,token,chat)
 if w:=call(a,"test-key",body);w.Code!=200||strings.Contains(w.Body.String(),token){t.Fatal("save failed",w.Code,strings.ReplaceAll(w.Body.String(),token,"[redacted]"))}
 if len(vault.values)!=1{t.Fatal("missing vault item")}
 a=app()
 if w:=call(a,"test-key",`{"action":"restore"}`);w.Code!=200{t.Fatal(w.Code,strings.ReplaceAll(w.Body.String(),token,"[redacted]"))}else{var v map[string]string;if json.Unmarshal(w.Body.Bytes(),&v)!=nil||v["chat"]!=chat||v["token"]!=token||v["username"]!="test_sales_bot"{t.Fatal("bad restore")};if w.Header().Get("Cache-Control")!="no-store"{t.Fatal("cacheable response")}}
 if w:=call(a,"test-key",`{"action":"forget"}`);w.Code!=200||len(vault.values)!=0{t.Fatal("forget failed",w.Code)}
}
