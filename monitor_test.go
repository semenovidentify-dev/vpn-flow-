package main
import("testing";"time";"net/http/httptest";"strings";"errors";"os";"net/http";"fmt";"encoding/json";"sync/atomic")
func TestMonitorCycleFiltersAndDeduplicates(t *testing.T){
 a:=&App{dir:t.TempDir()};stop:=make(chan struct{});cutoff:=time.Now().Add(-time.Minute).UTC()
 rows:=[]Record{
 {ID:"old",Message:"Нужен дизайнер для сайта Tilda",Link:"https://t.me/example/1",Date:cutoff.Add(-time.Hour).Format(time.RFC3339)},
 {ID:"new",Message:"Ищу специалиста по созданию логотипа",Link:"https://t.me/example/2",Date:cutoff.Add(time.Second).Format(time.RFC3339)},
 {ID:"market",Message:"Нужен дизайнер сайта",Link:"https://kwork.ru/project/123",Date:cutoff.Add(time.Second).Format(time.RFC3339)},
 {ID:"review",Message:"Нужен дизайнер лендинга. Напишите цену и сроки.",Link:"https://t.me/example/3",Date:cutoff.Add(time.Second).Format(time.RFC3339)},
 }
 fetch:=func()([]Record,string,error){return rows,"",nil}
 sends:=0;send:=func(l Lead)(int64,error){sends++;if l.ID!="new"{t.Fatal(l.ID)};return 42,nil}
 for i:=0;i<2;i++{if e:=a.monitorCycle(stop,cutoff,"-1001234567890",fetch,send);e!=nil{t.Fatal(e)}}
 if sends!=1||a.monitorSnapshot().Delivered!=1{t.Fatal(sends,a.monitorSnapshot())}
 s,e:=load(a.path(true));if e!=nil||len(s.Rows)!=3{t.Fatal(len(s.Rows),e)}
 close(stop);if e:=a.monitorCycle(stop,cutoff,"-1001234567890",func()([]Record,string,error){t.Fatal("fetch after stop");return nil,"",nil},send);e!=nil{t.Fatal(e)}
}
func TestMonitorPartialAndFailure(t *testing.T){
 a:=&App{dir:t.TempDir()};stop:=make(chan struct{});cutoff:=time.Now().Add(-time.Minute)
 rows:=[]Record{{ID:"1",Message:"Нужен дизайнер сайта Tilda",Link:"https://t.me/example/1",Date:cutoff.Add(time.Second).Format(time.RFC3339)}}
 send:=func(Lead)(int64,error){t.Fatal("unexpected send");return 0,nil}
 if e:=a.monitorCycle(stop,cutoff,"-1001234567890",func()([]Record,string,error){return rows,"Частичная загрузка",nil},send);e==nil{t.Fatal("partial not reported")}
 if _,e:=os.Stat(a.path(true));e!=nil{t.Fatal(e)}
 if e:=a.monitorCycle(stop,cutoff,"-1001234567890",func()([]Record,string,error){return nil,"",errors.New("HTTP 429")},send);e==nil{t.Fatal("failure not reported")}
}
func TestMonitorAPIRequiresApproval(t *testing.T){
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888"}
 call:=func(method,key,body string)*httptest.ResponseRecorder{r:=httptest.NewRequest(method,"http://"+a.host+"/api/monitor",strings.NewReader(body));r.Header.Set("X-Flow-Key",key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w}
 if call("GET","","").Code!=403||call("POST","secret",`{"action":"start"}`).Code!=400||call("GET","secret","").Code!=200{t.Fatal("monitor gate")}
 a.stopMonitor(true)
 w:=call("POST","secret",`{"action":"start","token":"test","bot_token":"123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","chat":"-1001234567890","confirm":true}`)
 if w.Code!=409{t.Fatal(w.Code)}
}

func TestMonitorLoopEndToEnd(t *testing.T){
 const token="123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
 const chat="-1001234567890"
 var sends atomic.Int32
 server:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  switch r.URL.Path{
  case "/bot"+token+"/getMe":fmt.Fprint(w,`{"ok":true,"result":{"id":123456789,"is_bot":true}}`)
  case "/bot"+token+"/getChat":fmt.Fprint(w,`{"ok":true,"result":{"id":-1001234567890,"title":"Test group","type":"supergroup","permissions":{"can_send_messages":true}}}`)
  case "/bot"+token+"/getChatMember":fmt.Fprint(w,`{"ok":true,"result":{"user":{"id":123456789},"status":"member"}}`)
  case "/bot"+token+"/sendMessage":
   var q map[string]any;if e:=json.NewDecoder(r.Body).Decode(&q);e!=nil||q["chat_id"]!=chat||!strings.Contains(fmt.Sprint(q["text"]),"https://t.me/example/42"){t.Error("bad group delivery",e)}
   sends.Add(1);fmt.Fprint(w,`{"ok":true,"result":{"message_id":42}}`)
  default:t.Error("unexpected endpoint");w.WriteHeader(404)
  }
 }));defer server.Close()
 a:=&App{dir:t.TempDir(),telegramTestBase:server.URL}
 stop,done:=make(chan struct{}),make(chan struct{})
 a.monitor.stop,a.monitor.done=stop,done
 a.monitor.status=MonitorStatus{Running:true,Phase:"connecting"}
 cutoff:=time.Now().Add(-time.Minute)
 var fetches atomic.Int32
 fetchRows:=func()([]Record,string,error){fetches.Add(1);return []Record{{ID:"new",Message:"Нужен дизайнер сайта на Tilda",Link:"https://t.me/example/42",Date:cutoff.Add(time.Second).UTC().Format(time.RFC3339)}},"",nil}
 go a.monitorLoopWithSource(MonitorRequest{BotToken:token,Chat:chat},stop,done,cutoff,fetchRows,20*time.Millisecond)
 deadline:=time.Now().Add(5*time.Second)
 for fetches.Load()<2&&time.Now().Before(deadline){time.Sleep(10*time.Millisecond)}
 a.stopMonitor(false)
 select{case <-done:case <-time.After(5*time.Second):t.Fatal("worker did not stop")}
 v:=a.monitorSnapshot();if sends.Load()!=1||fetches.Load()<2||v.Running||v.Phase!="idle"||v.Delivered!=1||v.Group!="Test group"{t.Fatal(sends.Load(),fetches.Load(),v)}
}

func TestPersonalAllowedChannelURL(t *testing.T){
 allowed:=map[string]bool{"https://t.me/example":true}
 for _,v:=range []string{"https://t.me/example/42","https://t.me/Example/42"}{if !allowedPersonalURL(v,allowed){t.Fatal(v)}}
 for _,v:=range []string{"https://t.me/example2/42","https://t.me/example/42?x=1","https://t.me/example/","https://t.me.evil/example/42"}{if allowedPersonalURL(v,allowed){t.Fatal(v)}}
}
func TestBusyTransportDoesNotPauseMonitor(t *testing.T){
 a:=&App{dir:t.TempDir()};a.remoteMu.Lock();defer a.remoteMu.Unlock()
 if e:=a.monitorCycle(make(chan struct{}),time.Now()," -1001234567890",func()([]Record,string,error){t.Fatal("fetch during contention");return nil,"",nil},func(Lead)(int64,error){t.Fatal("send during contention");return 0,nil});e!=nil{t.Fatal(e)}
}

func TestPersonalRemovedSourceDuringFetch(t *testing.T){
 a:=&App{dir:t.TempDir()};cutoff:=time.Now().Add(-time.Minute).UTC()
 if e:=writeSources(a.dir,[]SavedSource{{URL:"https://t.me/example"}});e!=nil{t.Fatal(e)}
 fetch:=func()([]Record,string,error){
  if e:=writeSources(a.dir,[]SavedSource{});e!=nil{t.Fatal(e)}
  return []Record{{ID:"42",Message:"Нужен дизайнер сайта Tilda",Link:"https://t.me/example/42",Date:cutoff.Add(time.Second).Format(time.RFC3339)}},"",nil
 }
 if e:=a.monitorCycleFor(make(chan struct{}),cutoff,"-1001234567890","telegram-personal","telegram",fetch,func(Lead)(int64,error){t.Fatal("removed source delivered");return 0,nil});e!=nil{t.Fatal(e)}
 s,e:=load(a.path(true));if e!=nil||len(s.Rows)!=0{t.Fatal("removed source imported",len(s.Rows),e)}
}
