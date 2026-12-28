//go:build android && cgo

// SPDX-License-Identifier: Apache-2.0
package main
/*
#include <stdint.h>
int obh_protect(void *callback, int fd);
*/
import "C"
import(
 "context"
 "errors"
 "net/netip"
 "strings"
 "sync"
 "time"
 "unsafe"
 "github.com/amnezia-vpn/amneziawg-go/v3/conn"
 "golang.org/x/sys/unix"
 awg "github.com/semenovidentify-dev/vpn-flow-/awg-lab"
)
type nativeHandle struct{
 id uint64
 session *awg.Session
 proxy *awg.Proxy
 direct *awg.DirectSession // exactly one of routed session/proxy or direct
 callback unsafe.Pointer // C-owned memory, released only after joined shutdown
}
var owner struct{
 sync.Mutex
 sequence uint64
 active *nativeHandle
}
func parseList(s string)([]netip.Addr,error){
 if strings.TrimSpace(s)==""{return nil,nil}
 parts:=strings.Split(s,",")
 if len(parts)>16{return nil,errors.New("too many addresses")}
 out:=make([]netip.Addr,0,len(parts))
 for _,part:=range parts{
  ip,e:=netip.ParseAddr(strings.TrimSpace(part));if e!=nil{return nil,e}
  out=append(out,ip)
 }
 return out,nil
}
func checkUAPI(s string)bool{
 if len(s)==0||len(s)>65536||strings.ContainsRune(s,0){return false}
 // Never let AWG initiate hostname resolution on an unselected physical
 // network. The Android importer must have pinned the endpoint already.
 for _,line:=range strings.Split(s,"\n"){
  key,val,ok:=strings.Cut(line,"=")
  if !ok{continue}
  if key=="fwmark"{return false}
  if key=="endpoint"{if _,e:=netip.ParseAddrPort(val);e!=nil{return false}}
 }
 return true
}
func newAndroidBind(callback unsafe.Pointer)(*awg.ProtectedBind,error){
 return awg.NewProtectedBindWithReceivers(conn.NewDefaultBind(),func(b conn.Bind,fns []conn.ReceiveFunc)error{
  peek,ok:=b.(conn.PeekLookAtSocketFd)
  if !ok||len(fns)==0{return errors.New("AWG bind cannot prove opened socket families")}
  seen:=map[int]bool{}
  for _,fn:=range fns{
   var fd int;var e error
   switch fn.PrettyName(){case "v4":fd,e=peek.PeekLookAtSocketFd4();case "v6":fd,e=peek.PeekLookAtSocketFd6();default:return errors.New("unknown socket family")}
   if e!=nil||fd<0{return errors.New("cannot protect opened socket")}
   if !seen[fd]{
    if C.obh_protect(callback,C.int(fd))!=1{return errors.New("socket rejected by Android owner")}
    seen[fd]=true
   }
  }
  return nil
 })
}
//export ObhStart
func ObhStart(uapi,addresses,dns *C.char,mtu C.int,user,pass *C.char,callback unsafe.Pointer) C.uint64_t{
 if callback==nil||uapi==nil||addresses==nil||dns==nil||user==nil||pass==nil{return 0}
 owner.Lock();defer owner.Unlock()
 if owner.active!=nil{return 0}
 conf:=C.GoString(uapi)
 if !checkUAPI(conf){return 0}
 ips,e:=parseList(C.GoString(addresses));if e!=nil{return 0}
 names,e:=parseList(C.GoString(dns));if e!=nil{return 0}
 bind,e:=newAndroidBind(callback);if e!=nil{return 0}
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
 s,e:=awg.NewSession(ctx,awg.NetstackConfig{Addresses:ips,DNS:names,MTU:int(mtu),UAPI:conf},bind);if e!=nil{return 0}
 proxy,e:=awg.NewProxy(s,C.GoString(user),C.GoString(pass));if e!=nil{s.Close();return 0}
 owner.sequence++;if owner.sequence==0{owner.sequence++}
 owner.active=&nativeHandle{id:owner.sequence,session:s,proxy:proxy,callback:callback}
 return C.uint64_t(owner.sequence)
}
//export ObhStartDirect
func ObhStartDirect(fd C.int,uapi *C.char,callback unsafe.Pointer) C.uint64_t {
 rawFD:=int(fd)
 // JNI transferred ownership even on failure. Until NewDirectSession is
 // called this function owns it. That constructor consumes it regardless.
 if rawFD<0{return 0}
 owner.Lock();defer owner.Unlock()
 if callback==nil||uapi==nil||owner.active!=nil{_ =unix.Close(rawFD);return 0}
 conf:=C.GoString(uapi)
 if !checkUAPI(conf){_ =unix.Close(rawFD);return 0}
 bind,e:=newAndroidBind(callback);if e!=nil{_ =unix.Close(rawFD);return 0}
 d,e:=awg.NewDirectSession(rawFD,conf,bind);if e!=nil{return 0}
 owner.sequence++;if owner.sequence==0{owner.sequence++}
 owner.active=&nativeHandle{id:owner.sequence,direct:d,callback:callback}
 return C.uint64_t(owner.sequence)
}
//export ObhHandshakeMillis
func ObhHandshakeMillis(id C.uint64_t) C.uint64_t {
 owner.Lock();defer owner.Unlock()
 h:=owner.active
 if h==nil||h.id!=uint64(id)||h.direct==nil{return 0}
 return C.uint64_t(h.direct.HandshakeMillis())
}
//export ObhPort
func ObhPort(id C.uint64_t) C.int {
 owner.Lock();defer owner.Unlock()
 h:=owner.active;if h==nil||h.id!=uint64(id)||h.proxy==nil{return 0}
 return C.int(h.proxy.Port())
}
//export ObhReceived
func ObhReceived(id C.uint64_t) C.uint64_t{
 owner.Lock();defer owner.Unlock()
 h:=owner.active;if h==nil||h.id!=uint64(id){return 0}
 if h.direct!=nil{return C.uint64_t(h.direct.ReceivedBytes())}
 return C.uint64_t(h.proxy.ReceivedBytes())
}
//export ObhSent
func ObhSent(id C.uint64_t) C.uint64_t{
 owner.Lock();defer owner.Unlock()
 h:=owner.active;if h==nil||h.id!=uint64(id)||h.direct==nil{return 0}
 return C.uint64_t(h.direct.SentBytes())
}
//export ObhDirectRunning
func ObhDirectRunning(id C.uint64_t) C.int {
 owner.Lock();defer owner.Unlock()
 h:=owner.active
 if h==nil||h.id!=uint64(id)||h.direct==nil||!h.direct.Running(){return 0}
 return 1
}
//export ObhRuntimeMetrics367
func ObhRuntimeMetrics367(id C.uint64_t,out *C.uint64_t,n C.int) C.int {
 owner.Lock();defer owner.Unlock()
 if owner.active==nil||owner.active.id!=uint64(id)||out==nil||int(n)!=awg.RuntimeMetrics367Count{return 0}
 values,ok:=awg.RuntimeMetrics367();if !ok{return 0}
 dst:=(*[awg.RuntimeMetrics367Count]C.uint64_t)(unsafe.Pointer(out))
 for i,value:=range values{dst[i]=C.uint64_t(value)}
 return 1
}
//export ObhStop
func ObhStop(id C.uint64_t) unsafe.Pointer{
 owner.Lock();defer owner.Unlock()
 h:=owner.active
 if h==nil||h.id!=uint64(id){return nil}
 if h.direct!=nil{h.direct.Close()}else{h.proxy.Close();h.session.Close()}
 owner.active=nil
 return h.callback
}
func main(){}
