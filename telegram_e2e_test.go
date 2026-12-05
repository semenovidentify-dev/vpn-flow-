package main
import("testing";"net/http";"net/http/httptest";"encoding/json";"strings";"sync/atomic";"fmt";"time")
func TestSimulatedTelegramFlow(t *testing.T){
 const token="123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef";const chat="-1001234567890"
 var pulls,sends atomic.Int32
 var reject atomic.Bool
 srv:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"{t.Error("unexpected method");w.WriteHeader(405);return}
 switch r.URL.Path{
 case "/bot"+token+"/getUpdates":
 pulls.Add(1);if reject.Load(){w.WriteHeader(429);return};if e:=r.ParseForm();e!=nil||r.Form.Has("offset"){t.Error("unexpected acknowledgment")};fmt.Fprint(w,`{"ok":true,"result":`+intakeFixture+`}`)
 case "/bot"+token+"/sendMessage":
 sends.Add(1);var v struct{Chat string `json:"chat_id"`;Text string `json:"text"`};if e:=json.NewDecoder(r.Body).Decode(&v);e!=nil||v.Chat!=chat||!strings.Contains(v.Text,"https://t.me/example_user/11")||!strings.Contains(v.Text,"не отправлен заказчику"){t.Error("bad notification",v)};fmt.Fprint(w,`{"ok":true,"result":{"message_id":4242}}`)
 default:t.Error("unexpected API call");w.WriteHeader(404)
 }}));defer srv.Close()
 dir:=t.TempDir();newApp:=func()*App{return &App{dir:dir,key:"secret",host:"127.0.0.1:8888",telegramTestBase:srv.URL}}
 a:=newApp()
 call:=func(method,path,body string,code int)*httptest.ResponseRecorder{r:=httptest.NewRequest(method,"http://"+a.host+path,strings.NewReader(body));r.Header.Set("X-Flow-Key","secret");w:=httptest.NewRecorder();a.ServeHTTP(w,r);if w.Code!=code{t.Fatalf("%s: %d != %d %s",path,w.Code,code,w.Body.String())};return w}
 call("POST","/api/sources",`{"action":"add","url":"@example_user","name":"Test channel"}`,200)
 req:=`{"token":"`+token+`","chat":"42","confirm":true}`
 call("POST","/api/providers",`{"id":"telegram","enabled":false}`,200)
 call("POST","/api/telegram-intake",req,409);if pulls.Load()!=0{t.Fatal("disabled provider requested network")}
 call("POST","/api/providers",`{"id":"telegram","enabled":true}`,200)
 reject.Store(true);call("POST","/api/telegram-intake",req,502)
 initial,e:=load(a.path(true));if e!=nil||len(initial.Rows)!=0{t.Fatal("failed request mutated data",e)}
 reject.Store(false)
 parse:=func(w *httptest.ResponseRecorder)Stats{var v Stats;if e:=json.Unmarshal(w.Body.Bytes(),&v);e!=nil{t.Fatal(e)};return v}
 start:=time.Now();v:=parse(call("POST","/api/telegram-intake",req,200));t.Logf("simulated intake: %s",time.Since(start));if v.Accepted!=1||v.ExcludedOrigin!=3||v.Timing==nil||!v.Timing.Wrote{t.Fatal(v)}
 a=newApp()
 v=parse(call("POST","/api/telegram-intake",req,200));if v.Duplicates!=1||v.Accepted!=0||v.Timing.Wrote{t.Fatal("repeated import",v)}
 var feed struct{Rows []Lead;Total int};w:=call("GET","/api/leads?mode=live&filter=all","",200);if e=json.Unmarshal(w.Body.Bytes(),&feed);e!=nil||feed.Total!=1||len(feed.Rows)!=1||feed.Rows[0].Draft==""{t.Fatal(feed,e)}
 row:=feed.Rows[0]
 body,_:=json.Marshal(NotifyRequest{Token:token,Chat:chat,ID:row.ID,Source:row.Source,Confirm:true})
 type Receipt struct{ID int64 `json:"message_id"`;Again bool `json:"already_sent"`}
 for i:=0;i<2;i++{var receipt Receipt;w=call("POST","/api/telegram-notify",string(body),200);if e=json.Unmarshal(w.Body.Bytes(),&receipt);e!=nil||receipt.ID!=4242||receipt.Again!=(i==1){t.Fatal(receipt,e)};a=newApp()}
 if sends.Load()!=1||pulls.Load()!=3{t.Fatal("network call counts",sends.Load(),pulls.Load())}
 t.Log("Telegram simulation OK: allowlist, provider off, 429, retry, dedup after restart, feed, notification and persisted receipt")
}
