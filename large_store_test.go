package main

import (
 "encoding/json"
 "fmt"
 "net/http/httptest"
 "os"
 "testing"
)

func syntheticStore(n int) Store {
 s:=Store{Rows:make([]Lead,0,n),Seen:make(map[string]bool,n)}
 for i:=0;i<n;i++ {
  id:=fmt.Sprint(i)
  state:="filtered"
  if i%10==0 {state="draft"}
  s.Rows=append(s.Rows,Lead{ID:id,Source:"manual-telegram",State:state,Message:"Нужен дизайнер сайта для проекта "+id,URL:"https://t.me/example/"+id,Received:"2026-12-05T10:00:00Z"})
  s.Seen["manual-telegram:"+id]=true
 }
 return s
}

func TestLargeStoreFeedAndCorruption(t *testing.T) {
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888"}
 if e:=save(a.path(true),syntheticStore(10000));e!=nil{t.Fatal(e)}
 request:=func()*httptest.ResponseRecorder {
  r:=httptest.NewRequest("GET","http://"+a.host+"/api/leads?mode=live&filter=all&offset=900",nil)
  r.Header.Set("X-Flow-Key",a.key)
  w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w
 }
 w:=request()
 var v struct{Rows []Lead;Total int;HasMore bool `json:"has_more"`}
 if e:=json.Unmarshal(w.Body.Bytes(),&v);e!=nil||w.Code!=200||v.Total!=1000||len(v.Rows)!=100||v.HasMore||v.Rows[99].ID!="0"{t.Fatal(w.Code,v.Total,len(v.Rows),e)}
 broken:=[]byte("{\"rows\":[")
 if e:=os.WriteFile(a.path(true),broken,0600);e!=nil{t.Fatal(e)}
 if request().Code!=500{t.Fatal("corrupted database not detected")}
 b,e:=os.ReadFile(a.path(true));if e!=nil||string(b)!=string(broken){t.Fatal("corrupted file was changed",e)}
}

func BenchmarkLargeStoreFeed(b *testing.B) {
 for _,n:=range []int{10000,100000}{
  b.Run(fmt.Sprint(n),func(b *testing.B){
   a:=&App{dir:b.TempDir(),key:"secret",host:"127.0.0.1:8888"}
   if e:=save(a.path(true),syntheticStore(n));e!=nil{b.Fatal(e)}
   b.ReportAllocs();b.ResetTimer()
   for i:=0;i<b.N;i++ {
    a.feedCache[1].reset(nil)
    r:=httptest.NewRequest("GET","http://"+a.host+"/api/leads?mode=live&filter=all",nil)
    r.Header.Set("X-Flow-Key",a.key)
    w:=httptest.NewRecorder();a.ServeHTTP(w,r)
    if w.Code!=200{b.Fatal(w.Code)}
   }
  })
 }
}
