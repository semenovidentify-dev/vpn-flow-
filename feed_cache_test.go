package main
import("testing";"net/http/httptest";"os";"fmt";"encoding/json")
func TestFeedCacheInvalidationAndLimits(t *testing.T){
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888"}
 if e:=save(a.path(true),syntheticStore(1000));e!=nil{t.Fatal(e)}
 if e:=save(a.path(false),syntheticStore(10));e!=nil{t.Fatal(e)}
 get:=func(query string)(int,[]byte){r:=httptest.NewRequest("GET","http://"+a.host+"/api/leads?"+query,nil);r.Header.Set("X-Flow-Key",a.key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w.Code,w.Body.Bytes()}
 query:="mode=live&filter=all"
 code,b:=get(query);if code!=200||len(a.feedCache[1].pages)!=1{t.Fatal(code)}
 code,b2:=get(query);if code!=200||string(b)!=string(b2){t.Fatal("warm result differs")}
 code,d:=get("filter=all");if code!=200||string(d)==string(b)||len(a.feedCache[0].pages)!=1{t.Fatal("demo/live separation")}
 for i:=0;i<20;i++{if c,_:=get(query+"&offset="+fmt.Sprint(i));c!=200{t.Fatal(c)}}
 if len(a.feedCache[1].pages)!=feedCachePages||len(a.feedCache[0].pages)!=1{t.Fatal("cache limit")}
 if e:=save(a.path(true),syntheticStore(1010));e!=nil{t.Fatal(e)}
 code,b2=get(query);var v struct{Total int};if e:=json.Unmarshal(b2,&v);e!=nil||code!=200||v.Total!=101||len(a.feedCache[1].pages)!=1{t.Fatal("atomic replacement cache invalidation",code,v,e)}
 if e:=os.WriteFile(a.path(true),[]byte("{"),0600);e!=nil{t.Fatal(e)}
 if code,_=get(query);code!=500||len(a.feedCache[1].pages)!=0{t.Fatal("corrupt cache not cleared",code)}
 if e:=os.Remove(a.path(true));e!=nil{t.Fatal(e)}
 code,b2=get(query);if e:=json.Unmarshal(b2,&v);e!=nil||code!=200||v.Total!=0{t.Fatal("deleted db",code,v,e)}
}
func TestFeedCacheOversize(t *testing.T){f,e:=os.Stat(t.TempDir());if e!=nil{t.Fatal(e)};c:=feedPageCache{info:f};c.put(feedPageKey{"all",0},make([]byte,feedCacheMaxBytes+1));if len(c.pages)!=0{t.Fatal("oversize entry cached")}}
func BenchmarkWarmLargeStoreFeed(b *testing.B){
 for _,n:=range []int{10000,100000}{b.Run(fmt.Sprint(n),func(b *testing.B){
  a:=&App{dir:b.TempDir(),key:"secret",host:"127.0.0.1:8888"}
  if e:=save(a.path(true),syntheticStore(n));e!=nil{b.Fatal(e)}
  call:=func(){r:=httptest.NewRequest("GET","http://"+a.host+"/api/leads?mode=live&filter=all",nil);r.Header.Set("X-Flow-Key",a.key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);if w.Code!=200{b.Fatal(w.Code)}}
  call();if len(a.feedCache[1].pages)!=1{b.Fatal("warmup failed")}
  b.ReportAllocs();b.ResetTimer();for i:=0;i<b.N;i++{call()}
 })}
}
