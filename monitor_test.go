package main
import("testing";"time";"net/http/httptest";"strings";"errors";"os")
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
