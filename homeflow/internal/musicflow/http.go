package musicflow

import (
 "crypto/subtle"
 "encoding/json"
 "errors"
 "io"
 "io/fs"
 "mime"
 "net"
 "net/http"
 "net/url"
 "regexp"
 "strings"
 "sync"
 "time"
)

// Both listeners share these channels. Only the loopback adapter may publish player state.
type Service struct {
 Player, Favorites *Channel
 pairing, adapter string
 web fs.FS
 coverMu sync.RWMutex
 key, mime string
 cover []byte
 cdn *http.Client
 slots chan struct{}
}

func NewService(pairing, adapter string, resources fs.FS) *Service {
 return &Service{Player:New(false),Favorites:New(true),pairing:pairing,adapter:adapter,web:resources,slots:make(chan struct{},2),
 cdn:&http.Client{Timeout:5*time.Second, Transport:&http.Transport{Proxy:nil,MaxIdleConnsPerHost:2,IdleConnTimeout:30*time.Second},CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}}}
}
func (s *Service) Paired(code string) bool {return code!="" && subtle.ConstantTimeCompare([]byte(s.pairing),[]byte(code))==1}

var files=map[string]string{"/music":"remote.html","/remote":"remote.html","/remote.html":"remote.html","/remote.css":"remote.css","/remote.js":"remote.js","/favorites-client.js":"favorites-client.js","/favorites-view.js":"favorites-view.js","/optics-map.png":"optics-map.png"}
var extensionOrigin=regexp.MustCompile(`^chrome-extension://[a-p]{32}$`)

func IsRoute(path string)bool {_,ok:=files[path];return ok || strings.HasPrefix(path,"/api/")}

func jsonErr(w http.ResponseWriter,code int,msg string) {w.Header().Set("Content-Type","application/json");w.WriteHeader(code);_=json.NewEncoder(w).Encode(map[string]string{"error":msg})}
func send(w http.ResponseWriter,v any){w.Header().Set("Content-Type","application/json");_=json.NewEncoder(w).Encode(v)}
func read(w http.ResponseWriter,r *http.Request,v any)error{
 typ,_,err:=mime.ParseMediaType(r.Header.Get("Content-Type"));if err!=nil||typ!="application/json"{return errors.New("Требуется JSON")}
 d:=json.NewDecoder(http.MaxBytesReader(w,r.Body,2<<20));d.DisallowUnknownFields()
 if err=d.Decode(v);err!=nil || d.Decode(new(any))!=io.EOF{return errors.New("Некорректный запрос")}
 return nil
}

// subnet is nil only on the explicit loopback socket. It is determined from the selected interface at bind time.
func(s *Service) Handler(host string,subnet *net.IPNet)http.Handler{
 return http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  w.Header().Set("Cache-Control","no-store");w.Header().Set("Referrer-Policy","no-referrer");w.Header().Set("X-Content-Type-Options","nosniff")
  peer,_,e:=net.SplitHostPort(r.RemoteAddr);ip:=net.ParseIP(peer);local:=subnet==nil
  if e!=nil || ip==nil || r.Host!=host || local && !ip.IsLoopback() || !local && (!ip.IsPrivate() || !subnet.Contains(ip)){jsonErr(w,403,"Доступ закрыт");return}
  path:=r.URL.Path
  if r.URL.IsAbs() || r.URL.EscapedPath()!=path || strings.Contains(path,"..") || strings.Contains(path,"//") {jsonErr(w,400,"Некорректный путь");return}
  origin:=r.Header.Get("Origin")
  if len(r.Header.Values("Origin"))>1 || origin!="" && origin!="http://"+host && !(local && extensionOrigin.MatchString(origin) && strings.HasPrefix(path,"/api/")) {jsonErr(w,403,"Недопустимый источник");return}
  if !local && path=="/"{path="/music"}
  if f,ok:=files[path];ok{
   if r.Method!="GET" && r.Method!="HEAD"{jsonErr(w,405,"Недопустимый метод");return}
   w.Header().Set("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
   b,err:=fs.ReadFile(s.web,f);if err!=nil {http.NotFound(w,r);return}
   w.Header().Set("Content-Type",mime.TypeByExtension(f[strings.LastIndex(f,"."):]))
   if r.Method=="GET"{_,_=w.Write(b)};return
  }
  fav:=strings.HasPrefix(path,"/api/favorites/")
  name:=strings.TrimPrefix(path,"/api/");ch:=s.Player
  if fav{name=strings.TrimPrefix(path,"/api/favorites/");ch=s.Favorites}
  if !strings.HasPrefix(path,"/api/"){http.NotFound(w,r);return}
  writer:=name=="poll" || name=="ack" || name=="probe" || name=="cover/upload"
  if writer && !local {http.NotFound(w,r);return}
  if fav&&writer {
   if s.adapter=="" || subtle.ConstantTimeCompare([]byte(r.Header.Get("X-MusicFlow-Pilot-Adapter")),[]byte(s.adapter))!=1{jsonErr(w,401,"Проверь сопряжение расширения");return}
  }else if !s.Paired(strings.TrimPrefix(r.Header.Get("Authorization"),"Bearer ")) || !strings.HasPrefix(r.Header.Get("Authorization"),"Bearer "){jsonErr(w,401,"Проверь код подключения");return}
  method:="GET"
  switch name{
  case "poll","ack","command":method="POST"
  case "cover/upload":if fav{http.NotFound(w,r);return};method="POST"
  case "probe":if !fav{http.NotFound(w,r);return}
  case "cover/adjacent":if fav{http.NotFound(w,r);return}
  case "status","cover":
  default:http.NotFound(w,r);return
  }
  if r.Method!=method{jsonErr(w,405,"Недопустимый метод");return}
  switch name{
  case "probe":send(w,map[string]bool{"ok":true})
  case "status":send(w,ch.Status(r.Context(),r.URL.Query().Get("wait")))
  case "command":
   var in struct{Action string; Value json.RawMessage}
   if read(w,r,&in)!=nil{jsonErr(w,400,"Некорректная команда");return}
   id,err:=ch.Submit(in.Action,in.Value);if err!=nil{jsonErr(w,409,err.Error());return};send(w,map[string]any{"queued":true,"id":id})
  case "poll":
   var in struct{State State};if read(w,r,&in)!=nil{jsonErr(w,400,"Некорректное состояние");return}
   command,err:=ch.Poll(in.State);if err!=nil{jsonErr(w,400,err.Error());return}
   key:=trackCover(in.State)
   s.coverMu.RLock();cached:=key!="" && key==s.key;s.coverMu.RUnlock()
   send(w,map[string]any{"command":command,"cover_cached":cached})
  case "ack":
   var in struct{ID string;OK *bool;Error string;State State}
   if read(w,r,&in)!=nil || in.OK==nil{jsonErr(w,400,"Некорректное подтверждение");return}
   if err:=ch.Ack(in.ID,*in.OK,in.Error,in.State);err!=nil{jsonErr(w,409,err.Error());return};send(w,map[string]bool{"ok":true})
  case "cover/upload":s.upload(w,r)
  case "cover","cover/adjacent":
   if fav||name=="cover/adjacent"{favoriteCover(s.cdn,s.slots,w,r);return}
   key,err:=url.PathUnescape(r.Header.Get("X-MusicFlow-Cover-Key"))
   s.coverMu.RLock();b,stored,typ:=s.cover,s.key,s.mime;s.coverMu.RUnlock()
   if err!=nil || key=="" || key!=stored || key!=trackCover(s.Player.Status(r.Context(),"").State){http.NotFound(w,r);return}
   w.Header().Set("Content-Type",typ);_,_=w.Write(b)
  }
 })
}
func trackCover(s State)string{var t struct{Cover string};_=json.Unmarshal(s["track"],&t);return t.Cover}
func(s *Service)upload(w http.ResponseWriter,r *http.Request){
 key:=r.Header.Get("X-MusicFlow-Cover")
 if key==""||len(key)>4096||key!=trackCover(s.Player.Status(r.Context(),"").State){jsonErr(w,409,"Обложка изменилась");return}
 b,e:=io.ReadAll(http.MaxBytesReader(w,r.Body,2<<20));if e!=nil{jsonErr(w,413,"Большая обложка");return}
 typ:=http.DetectContentType(b)
 switch typ{case "image/jpeg","image/png","image/webp","image/gif":default:jsonErr(w,415,"Формат обложки");return}
 s.coverMu.Lock();s.key,s.cover,s.mime=key,b,typ;s.coverMu.Unlock();send(w,map[string]bool{"ok":true})
}
