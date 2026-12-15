package main

import (
 "context"
 "errors"
 "net"
 "net/http"
 "os"
 "path/filepath"
 "sort"
 "strings"
 "sync"
 "time"

 "homeflow/internal/musicflow"
)

type musicLANAddress struct {
 IP string `json:"ip"`
 Interface string `json:"interface"`
 network *net.IPNet
}

func musicLANAddresses() []musicLANAddress {
 interfaces,err:=net.Interfaces()
 if err!=nil{return nil}
 var list []musicLANAddress
 seen:=map[string]bool{}
 for _,iface:=range interfaces{
  if iface.Flags&net.FlagUp==0||iface.Flags&net.FlagLoopback!=0{continue}
  addrs,err:=iface.Addrs();if err!=nil{continue}
  for _,addr:=range addrs{
   n,ok:=addr.(*net.IPNet);if !ok{continue}
   ip:=n.IP.To4();ones,bits:=n.Mask.Size()
   if ip==nil||!ip.IsPrivate()||bits!=32||ones<=0||seen[ip.String()]{continue}
   seen[ip.String()]=true
   list=append(list,musicLANAddress{IP:ip.String(),Interface:iface.Name,network:&net.IPNet{IP:ip,Mask:n.Mask}})
  }
 }
 sort.Slice(list,func(i,j int)bool{return list[i].IP<list[j].IP})
 return list
}

// Both secrets are the exact values accepted by this in-process MusicFlow,
// not a fresh read of a possibly changed file. Only a local, authenticated
// Home Flow request may reveal them; status and logs never include secrets.
type musicConnections struct{
 mu sync.Mutex
 service *musicflow.Service
 pairing,adapter,path string
 addresses func()[]musicLANAddress
 listen func(string,string)(net.Listener,error)
 server *http.Server
 ip,selected,problem string
 closed bool
}
func newMusicConnections(service *musicflow.Service,pairing,adapter,stateDir string)*musicConnections{
 return &musicConnections{service:service,pairing:pairing,adapter:adapter,path:filepath.Join(stateDir,"music-lan-ipv4"),addresses:musicLANAddresses,listen:net.Listen}
}
func(m *musicConnections) persist(ip string)error{
 dir,e:=os.Lstat(filepath.Dir(m.path));if e!=nil||!dir.IsDir(){return errors.New("Папка настроек недоступна")}
 f,e:=os.Lstat(m.path)
 if e==nil&&!f.Mode().IsRegular(){return errors.New("Небезопасный файл настроек")}
 if e!=nil&&!os.IsNotExist(e){return e}
 if ip==""{if e==nil{return os.Remove(m.path)};return nil}
 return atomicPrivateFile(m.path,[]byte(ip+"\n"))
}
func(m *musicConnections) enableLocked(ip string,persist bool)error{
 if m.closed{return errors.New("Home Flow завершает работу")}
 parsed:=net.ParseIP(ip)
 if parsed==nil||parsed.To4()==nil||parsed.String()!=ip||!parsed.IsPrivate(){return errors.New("Выбери локальный IPv4")}
 var address *musicLANAddress
 for _,a:=range m.addresses(){if a.IP==ip&&a.network!=nil{v:=a;address=&v;break}}
 if address==nil{return errors.New("Этот адрес больше не назначен Mac")}
 if m.server!=nil&&m.ip==ip{return nil}
 host:=net.JoinHostPort(ip,"8766")
 ln,e:=m.listen("tcp4",host);if e!=nil{return errors.New("Не удалось открыть выбранный локальный адрес на порту 8766")}
 if persist{if e=m.persist(ip);e!=nil{_ = ln.Close();return e}}
 srv:=&http.Server{Handler:m.service.Handler(host,address.network),ReadHeaderTimeout:4*time.Second,ReadTimeout:8*time.Second,WriteTimeout:12*time.Second,IdleTimeout:30*time.Second,MaxHeaderBytes:16384}
 old:=m.server
 m.server=srv;m.ip=ip;m.selected=ip;m.problem=""
 go func(){
  if err:=srv.Serve(ln);err!=nil&&err!=http.ErrServerClosed{
   m.mu.Lock();defer m.mu.Unlock()
   if m.server==srv{m.server=nil;m.ip="";m.problem="Локальный пульт остановлен"}
  }
 }()
 if old!=nil{_ = old.Close()}
 return nil
}
func(m *musicConnections) start(){
 m.mu.Lock();defer m.mu.Unlock()
 b,e:=privateUIFile(m.path,64)
 if os.IsNotExist(e){return}
 if e!=nil{m.problem="Сохранённая настройка LAN не прочитана";return}
 m.selected=strings.TrimSpace(string(b))
 if e=m.enableLocked(m.selected,false);e!=nil{m.problem=e.Error()}
}
func(m *musicConnections) close(){
 m.mu.Lock();defer m.mu.Unlock();m.closed=true
 if m.server!=nil{_ = m.server.Close();m.server=nil;m.ip=""}
}
func(m *musicConnections) command(ctx context.Context,action,ip string)object{
 m.mu.Lock();defer m.mu.Unlock()
 if m.closed||ctx.Err()!=nil{return failure(errors.New("Сеанс завершён"))}
 switch action{
 case "status":
 case "enable":
  if e:=m.enableLocked(ip,true);e!=nil{return failure(e)}
 case "disable":
  if e:=m.persist("");e!=nil{return failure(e)}
  if m.server!=nil{_ = m.server.Close();m.server=nil}
  m.ip="";m.selected="";m.problem=""
 case "reveal":
  if ip!=""{return failure(errors.New("Недопустимый параметр"))}
  link:="";if m.server!=nil{link="http://"+net.JoinHostPort(m.ip,"8766")+"/#"+m.pairing}
  return ok(object{"pairing_code":m.pairing,"local_url":"http://127.0.0.1:8766/music#"+m.pairing,"android_url":link})
 case "adapter":
  if ip!=""{return failure(errors.New("Недопустимый параметр"))}
  return ok(object{"adapter_key":m.adapter})
 default:return failure(errors.New("Неизвестное действие MusicFlow"))
 }
 // Report the actual listener and the actual player connection separately.
 return ok(object{"player_online":m.service.Player.Status(ctx,"").Online,"favorites_online":m.service.Favorites.Status(ctx,"").Online,
  "lan_enabled":m.server!=nil,"lan_ip":m.ip,"lan_selected":m.selected,"lan_error":m.problem,"addresses":m.addresses()})
}
