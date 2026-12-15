package main
import (
 "context"
 "encoding/json"
 "fmt"
 "net/http"
 "net/http/httptest"
 "path/filepath"
 "strings"
 "testing"
)
func TestV12MusicSelection(t *testing.T){
 key:=strings.Repeat("a",32)
 tracks:=[]object{{"id":"m1","title":"Маугли II","artist":"Guf"},{"id":"m2","title":"Город","artist":"Artist"},{"id":"m3","title":"Город","artist":"Other"}}
 idx:=1;playing:=false;last:="";calls:=[]string{}
 server:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  if r.Header.Get("Authorization")!="Bearer "+key{w.WriteHeader(401);return}
  switch r.URL.Path{
  case "/api/status":
   v:=object{"online":true,"state":object{"playing":playing,"track":tracks[idx],"playlist":object{"source":"queue","items":tracks}}}
   if last!=""{v["result"]=object{"id":last,"ok":true}}
   json.NewEncoder(w).Encode(v)
  case "/api/command":
   var b object
   if json.NewDecoder(r.Body).Decode(&b)!=nil{w.WriteHeader(400);return}
   a,_:=b["action"].(string);calls=append(calls,a)
   switch a{case "select_track":if b["value"]!="m1"{t.Error("wrong id",b)};idx=0;case "play":playing=true;default:t.Error("unexpected command",b)}
   last=fmt.Sprintf("cmd-%d",len(calls));json.NewEncoder(w).Encode(object{"id":last})
  default:w.WriteHeader(404)
  }
 }))
 defer server.Close()
 m:=&musicBridge{path: filepath.Join(t.TempDir(),"music.key"), service: &fixtureMusicClient{base:server.URL,client:server.Client(),key:key}}
 ctx:=context.Background()
 if r:=m.pair(ctx,key);r["ok"]!=true{t.Fatal(r)}
 if r:=m.command(ctx,"find_track","Гуф Маугли 2");r["ok"]!=true||len(r["matches"].([]object))!=1{t.Fatal(r)}
 if r:=m.command(ctx,"play_track","Город");r["ok"]!=false||len(calls)!=0{t.Fatal(r,calls)}
 if r:=m.command(ctx,"play_track","Неизвестный трек");r["ok"]!=false||len(calls)!=0{t.Fatal(r,calls)}
 if r:=m.command(ctx,"play_track","Гуф Маугли 2");r["ok"]!=true||!playing||strings.Join(calls,",")!="select_track,play"{t.Fatal(r,calls)}
 if r:=m.command(ctx,"play_artist","Гуф");r["ok"]!=true||len(calls)!=2{t.Fatal(r,calls)}
}
