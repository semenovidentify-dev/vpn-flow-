package main

import (
 "context"
 "crypto/rand"
 "crypto/sha256"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io/fs"
 "log"
 "net/http"
 "os"
 "path/filepath"
 "strings"

 "homeflow/internal/musicflow"
)

// Local modules share the host lifecycle. Remote listeners get a dedicated handler.
type localModule interface{
 Handles(string) bool
 Local(string) http.Handler
}
type homeCore struct{
 modules []localModule
 music *musicflow.Service
 connections *musicConnections
 stateDir string
}
// An Audio Flow integration owns its realtime worker and stops it on cancellation.
type audioProcessor interface{Run(context.Context) error}
type musicModule struct{service *musicflow.Service}
func (m musicModule) Handles(p string)bool{return musicflow.IsRoute(p)}
func (m musicModule) Local(host string)http.Handler{return m.service.Handler(host,nil)}

type inProcessMusic struct{*musicflow.Service}
func (m inProcessMusic) Status(ctx context.Context,wait string)(musicStatus,error){
 raw:=m.Player.Status(ctx,wait)
 var out musicStatus
 b,err:=json.Marshal(raw.State);if err!=nil{return out,err}
 if err=json.Unmarshal(b,&out.State);err!=nil{return out,err}
 out.Online,out.AckWait=raw.Online,true
 if raw.Result!=nil{out.Result=&struct { ID string `json:"id"`;OK bool `json:"ok"`;Error string `json:"error"` }{raw.Result.ID,raw.Result.OK,raw.Result.Error}}
 return out,nil
}
func(m inProcessMusic) Submit(ctx context.Context,body object)(string,error){
 if ctx.Err()!=nil{return "",ctx.Err()}
 action,_:=body["action"].(string);raw,e:=json.Marshal(body["value"]);if e!=nil{return "",e}
 return m.Player.Submit(action,raw)
}
func(c *homeCore) voiceMusic()*musicBridge{
 m:=&musicBridge{path:filepath.Join(c.stateDir,"music.key")}
 if c.music!=nil{m.service=inProcessMusic{c.music}}
 return m
}
func(c *homeCore)loopback(host string,voice http.Handler)http.Handler{
 type route struct{module localModule;handler http.Handler}
 var routes []route
 for _,m:=range c.modules{routes=append(routes,route{m,m.Local(host)})}
 return http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  for _,m:=range routes{if m.module.Handles(r.URL.Path){m.handler.ServeHTTP(w,r);return}}
  voice.ServeHTTP(w,r)
 })
}

func validMusicSecret(s string,n int)bool{
 if len(s)!=n || s!=strings.ToLower(s){return false};_,e:=hex.DecodeString(s);return e==nil
}
func readMusicSecret(path string,n int)(string,error){
 i,e:=os.Lstat(path);if e!=nil{return "",e}
 if !i.Mode().IsRegular()||i.Size()>128{return "",errors.New("неверный файл сопряжения")}
 b,e:=os.ReadFile(path);if e!=nil{return "",e};v:=strings.TrimSpace(string(b));if !validMusicSecret(v,n){return "",errors.New("неверный формат сопряжения")};return v,nil
}
// Publish complete keys without replacing an existing MusicFlow pairing during startup races.
func loadMusicSecret(path string,n int,fallback string)(string,error){
 if s,e:=readMusicSecret(path,n);!os.IsNotExist(e){return s,e}
 var v string
 if fallback!="" {s,e:=readMusicSecret(fallback,n);if e!=nil&&!os.IsNotExist(e){return "",e};v=s}
 if v==""{b:=make([]byte,n/2);if _,e:=rand.Read(b);e!=nil{return "",e};v=hex.EncodeToString(b)}
 dir:=filepath.Dir(path);if e:=os.MkdirAll(dir,0700);e!=nil{return "",e}
 d,e:=os.Lstat(dir);if e!=nil||!d.IsDir(){return "",errors.New("неверная папка сопряжения")}
 f,e:=os.CreateTemp(dir,".pair-*");if e!=nil{return "",e};defer os.Remove(f.Name())
 if _,e=f.WriteString(v);e!=nil{f.Close();return "",e};if e=f.Close();e!=nil{return "",e}
 if e=os.Link(f.Name(),path);e!=nil && !os.IsExist(e){return "",e}
 return readMusicSecret(path,n)
}

func newHomeCore(stateDir string)*homeCore{
 c:=&homeCore{stateDir:stateDir}
 home,e:=os.UserHomeDir();if e!=nil{log.Print("Music Flow: домашняя папка недоступна");return c}
 pairing,e:=loadMusicSecret(filepath.Join(home,".musicflow","pairing-key"),32,filepath.Join(stateDir,"music.key"))
 if e!=nil{log.Print("Music Flow: проверь файл сопряжения пульта");return c}
 adapter,e:=loadMusicSecret(filepath.Join(home,"Library","Application Support","MusicFlow Favorites Beta","adapter.key"),48,"")
 if e!=nil{log.Print("Music Flow: проверь файл сопряжения расширения");return c}
 c.music=musicflow.NewService(pairing,adapter,pinnedWeb{os.DirFS(filepath.Join(stateDir,"MusicUI-0.39.10"))})
 c.connections=newMusicConnections(c.music,pairing,adapter,stateDir)
 c.modules=append(c.modules,musicModule{c.music})
 return c
}

type pinnedWeb struct{fs.FS}
func(p pinnedWeb) ReadFile(name string)([]byte,error){
 want,ok:=musicWebHashes[name];if !ok{return nil,fs.ErrNotExist}
 b,e:=fs.ReadFile(p.FS,name);if e!=nil{return nil,e}
 if fmt.Sprintf("%x",sha256.Sum256(b))!=want{return nil,errors.New("неверная версия пульта")}
 return b,nil
}
func(c *homeCore)startMusicLAN(stateDir string)func(){
 if c.connections==nil{return func(){}}
 c.connections.start()
 return c.connections.close
}

var musicWebHashes=map[string]string{
"favorites-client.js":"6266c623567bd303feb649cb6bd1460e93346805a88f75b4575c65a725bb6e49",
"favorites-view.js":"f6a6c16bbfd1a990997f1daed84669a43982e86431ad250e61c72bd9b96eb9bd",
"optics-map.png":"77feab170f4da62a2c55a76c07312c2715fd1466d627ea8c20f2cc64a740d45f",
"remote.css":"32f274e30414f546221569cacc60b7df07f2b10db6025f955b043001892e36e2",
"remote.html":"0c50b258ee2c84bc0412cb7600772900876bdbcb93c1a8f3382262f07d7658f7",
"remote.js":"24f485f0e050725254228273da2c499ffdac5724b954c0dc17e75ad944709d46",
}

