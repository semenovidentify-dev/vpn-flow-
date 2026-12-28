// SPDX-License-Identifier: Apache-2.0
package awglab

import (
 "bytes"
 "context"
 "crypto/subtle"
 "encoding/binary"
 "errors"
 "io"
 "net"
 "strconv"
 "sync"
 "sync/atomic"
 "time"
)
const (
 maxConnections=32
 maxAssocFlows=16
 connectTimeout=8*time.Second
 udpIdleTimeout=35*time.Second
)

type Dialer interface{ DialContext(context.Context,string,string)(net.Conn,error) }

// Proxy is a strictly loopback, password-authenticated SOCKS5-to-AWG seam.
// It accepts TCP CONNECT and UDP ASSOCIATE, never binds an Android VPN or
// opens external sockets. The supplied dialer must be the AWG netstack.
type Proxy struct{
 listener net.Listener
 dial Dialer
 user,pass []byte
 ctx context.Context
 cancel context.CancelFunc
 mu sync.Mutex
 closed bool
 clients map[net.Conn]struct{}
 wg sync.WaitGroup
 received atomic.Uint64
}
func NewProxy(dial Dialer,user,pass string)(*Proxy,error){
 if dial==nil||len(user)==0||len(user)>255||len(pass)==0||len(pass)>255{
  return nil,errors.New("missing valid loopback proxy credentials")
 }
 l,e:=net.Listen("tcp4","127.0.0.1:0");if e!=nil{return nil,e}
 ctx,cancel:=context.WithCancel(context.Background())
 p:=&Proxy{listener:l,dial:dial,user:[]byte(user),pass:[]byte(pass),ctx:ctx,cancel:cancel,clients:make(map[net.Conn]struct{})}
 p.wg.Add(1);go p.accept()
 return p,nil
}
// ReceivedBytes only counts tunneled payload received from the AWG netstack.
func(p *Proxy) ReceivedBytes() uint64 { return p.received.Load() }
func(p *Proxy) Port() int {return p.listener.Addr().(*net.TCPAddr).Port}
func(p *Proxy) Close(){
 p.mu.Lock()
 if !p.closed{p.closed=true;p.cancel();p.listener.Close();for c:=range p.clients{c.Close()}}
 p.mu.Unlock()
 p.wg.Wait()
 p.mu.Lock();clear(p.user);clear(p.pass);p.mu.Unlock()
}
func(p *Proxy) accept(){
 defer p.wg.Done()
 for{
  c,e:=p.listener.Accept();if e!=nil{return}
  p.mu.Lock()
  if p.closed||len(p.clients)>=maxConnections{p.mu.Unlock();c.Close();continue}
  p.clients[c]=struct{}{};p.wg.Add(1);p.mu.Unlock()
  go func(){
   defer p.wg.Done()
   defer func(){c.Close();p.mu.Lock();delete(p.clients,c);p.mu.Unlock()}()
   p.handle(c)
  }()
 }
}
func readFull(r io.Reader,n int)([]byte,error){p:=make([]byte,n);_,e:=io.ReadFull(r,p);return p,e}
func writeAll(w io.Writer,b []byte)error{for len(b)>0{n,e:=w.Write(b);if e!=nil{return e};if n<=0{return io.ErrShortWrite};b=b[n:]};return nil}
func(p *Proxy) authenticate(c net.Conn)error{
 h,e:=readFull(c,2);if e!=nil||h[0]!=5||h[1]==0{return errors.New("bad greeting")}
 m,e:=readFull(c,int(h[1]));if e!=nil{return e}
 if !bytes.Contains(m,[]byte{2}){_ =writeAll(c,[]byte{5,255});return errors.New("auth required")}
 if e=writeAll(c,[]byte{5,2});e!=nil{return e}
 a,e:=readFull(c,2);if e!=nil||a[0]!=1||a[1]==0{return errors.New("bad authentication")}
 u,e:=readFull(c,int(a[1]));if e!=nil{return e}
 n,e:=readFull(c,1);if e!=nil||n[0]==0{return errors.New("bad authentication")}
 pass,e:=readFull(c,int(n[0]));if e!=nil{return e};defer clear(pass)
 success:=subtle.ConstantTimeCompare(u,p.user)&subtle.ConstantTimeCompare(pass,p.pass)
 if success!=1{_ = writeAll(c,[]byte{1,1});return errors.New("authentication failed")}
 return writeAll(c,[]byte{1,0})
}
type socksAddress struct{host string;port int;wire []byte}
func readAddress(r io.Reader)(socksAddress,error){
 t,e:=readFull(r,1);if e!=nil{return socksAddress{},e}
 var raw []byte
 var host string
 switch t[0]{
 case 1:raw,e=readFull(r,4);if e==nil{host=net.IP(raw).String()}
 case 4:raw,e=readFull(r,16);if e==nil{host=net.IP(raw).String()}
 case 3:
  var n []byte;n,e=readFull(r,1)
  if e!=nil||n[0]==0{return socksAddress{},errors.New("bad domain")}
  var d []byte;d,e=readFull(r,int(n[0]));if e==nil{host=string(d);raw=append(n,d...)}
 default:return socksAddress{},errors.New("unknown address type")
 }
 if e!=nil{return socksAddress{},e}
 b,e:=readFull(r,2);if e!=nil{return socksAddress{},e}
 return socksAddress{host:host,port:int(binary.BigEndian.Uint16(b)),wire:append(append(t,raw...),b...)},nil
}
func (a socksAddress) String()string{return net.JoinHostPort(a.host,strconv.Itoa(a.port))}
func numericWire(a net.Addr)[]byte{
 var ip net.IP;var port int
 switch x:=a.(type){case *net.UDPAddr:ip=x.IP;port=x.Port;case *net.TCPAddr:ip=x.IP;port=x.Port;default:return nil}
 if port<0||port>65535{return nil}
 var out []byte
 if v4:=ip.To4();v4!=nil{out=append([]byte{1},v4...)}else if v6:=ip.To16();v6!=nil{out=append([]byte{4},v6...)}else{return nil}
 return binary.BigEndian.AppendUint16(out,uint16(port))
}
func reply(c net.Conn,status byte,addr net.Addr)error{
 wire:=numericWire(addr);if len(wire)==0{wire=[]byte{1,0,0,0,0,0,0}}
 return writeAll(c,append([]byte{5,status,0},wire...))
}
func(p *Proxy) handle(c net.Conn){
 _=c.SetDeadline(time.Now().Add(connectTimeout))
 if p.authenticate(c)!=nil{return}
 h,e:=readFull(c,3);if e!=nil||h[0]!=5||h[2]!=0{return}
 a,e:=readAddress(c);if e!=nil{_ = reply(c,8,nil);return}
 switch h[1]{
 case 1:
  if a.port==0{_ = reply(c,8,nil);return}
  ctx,cancel:=context.WithTimeout(p.ctx,connectTimeout)
  remote,e:=p.dial.DialContext(ctx,"tcp",a.String());cancel()
  if e!=nil{_ =reply(c,5,nil);return};defer remote.Close()
  if reply(c,0,remote.LocalAddr())!=nil{return};_ =c.SetDeadline(time.Time{})
  p.relay(c,remote)
 case 3:
  // The pinned Rust SOCKS client declares its actual UDP socket endpoint.
  // Never infer its port from an unauthenticated first datagram.
  ip:=net.ParseIP(a.host);peer,ok:=c.RemoteAddr().(*net.TCPAddr)
  if !ok||ip==nil||!ip.IsLoopback()||a.port==0||!ip.Equal(peer.IP){
   _=reply(c,2,nil);return
  }
  p.udpAssociate(c,&net.UDPAddr{IP:ip,Port:a.port})
 default:_ =reply(c,7,nil)
 }
}
func(p *Proxy)relay(a,b net.Conn){
 // One cancellation watcher, no timer/tick. Half-close where supported.
 done:=make(chan struct{},2);stop:=make(chan struct{})
 go func(){select{case <-p.ctx.Done():a.Close();b.Close();case <-stop:}}()
 copyOne:=func(dst,src net.Conn,receive bool){
  if receive{ _,_=io.Copy(dst,receivedReader{src,&p.received}) }else{ _,_=io.Copy(dst,src) }
  if h,ok:=dst.(interface{CloseWrite()error});ok{_ =h.CloseWrite()}else{dst.Close();src.Close()}
  done<-struct{}{}
 }
 go copyOne(a,b,true);go copyOne(b,a,false);<-done;<-done;close(stop)
}
type receivedReader struct{r io.Reader;n *atomic.Uint64}
func(r receivedReader)Read(b []byte)(int,error){n,e:=r.r.Read(b);if n>0{r.n.Add(uint64(n))};return n,e}
type packetFlow struct{c net.Conn}

// One response frame belongs exclusively to a single destination-flow goroutine.
// The fixed SOCKS5 RSV/FRAG/address header is written once; a synchronous
// WriteToUDP finishes using this datagram before the next remote Read.
type udpResponseFrame struct {
 packet []byte
 header int
}
func newUDPResponseFrame(wire []byte)udpResponseFrame {
 header:=3+len(wire)
 packet:=make([]byte,header+65535) // keep the original full 65535-byte read width
 copy(packet[3:header],wire)
 return udpResponseFrame{packet:packet,header:header}
}
func(f udpResponseFrame) payload()[]byte{return f.packet[f.header:]}
func(f udpResponseFrame) datagram(n int)[]byte {
 // Never truncate an oversized reply to fit the IPv4 loopback UDP limit.
 if n<0||n>len(f.payload())||n>65507-f.header{return nil}
 return f.packet[:f.header+n]
}

func(p *Proxy)udpAssociate(tcp net.Conn,client *net.UDPAddr){
 u,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:net.IPv4(127,0,0,1)})
 if e!=nil{_ =reply(tcp,1,nil);return}
 defer u.Close()
 if reply(tcp,0,u.LocalAddr())!=nil{return}
 _=tcp.SetDeadline(time.Time{})
 ctx,cancel:=context.WithCancel(p.ctx);defer cancel()
 var wg sync.WaitGroup
 var mu sync.Mutex
 flows:=map[string]*packetFlow{}
 // When the authenticated controlling TCP closes, release relay + all flows.
 wg.Add(1);go func(){defer wg.Done();_,_=io.Copy(io.Discard,tcp);cancel();u.Close()}()
 defer func(){
  tcp.Close();cancel()
  mu.Lock();for _,f:=range flows{f.c.Close()};mu.Unlock()
  wg.Wait()
 }()
 buf:=make([]byte,65535)
 for{
  n,addr,e:=u.ReadFromUDP(buf);if e!=nil{return}
  if addr.Port!=client.Port||!addr.IP.Equal(client.IP)||n<4||
   buf[0]!=0||buf[1]!=0||buf[2]!=0{continue}
  r:=bytes.NewReader(buf[3:n]);dst,e:=readAddress(r);if e!=nil||dst.port==0{continue}
  data:=buf[n-r.Len():n];key:=dst.String()
  mu.Lock();flow:=flows[key];size:=len(flows);mu.Unlock()
  if flow==nil{
   if size>=maxAssocFlows{continue}
   dctx,dcancel:=context.WithTimeout(ctx,connectTimeout)
   remote,e:=p.dial.DialContext(dctx,"udp",key);dcancel()
   if e!=nil{continue}
   flow=&packetFlow{c:remote}
   mu.Lock();flows[key]=flow;mu.Unlock()
   wg.Add(1)
   go func(f *packetFlow,k string,fallback []byte){
    defer wg.Done()
    defer func(){f.c.Close();mu.Lock();if flows[k]==f{delete(flows,k)};mu.Unlock()}()
    wire:=numericWire(f.c.RemoteAddr());if len(wire)==0{wire=fallback}
    response:=newUDPResponseFrame(wire)
    for{
     f.c.SetReadDeadline(time.Now().Add(udpIdleTimeout))
     n,e:=f.c.Read(response.payload());if e!=nil{return}
     packet:=response.datagram(n);if packet==nil{continue}
     if _,e=u.WriteToUDP(packet,client);e!=nil{return};p.received.Add(uint64(n))
    }
   }(flow,key,dst.wire)
  }
  _=flow.c.SetWriteDeadline(time.Now().Add(connectTimeout))
  if _,e=flow.c.Write(data);e!=nil{flow.c.Close()}
 }
}
