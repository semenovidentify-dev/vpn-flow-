package awglab

import (
 "context"
 "io"
 "net"
 "os"
 "strconv"
 "sync"
 "sync/atomic"
 "testing"
 "time"
)

type lifecycleDial369 func(context.Context,string,string)(net.Conn,error)
func(d lifecycleDial369) DialContext(c context.Context,n,a string)(net.Conn,error){return d(c,n,a)}

type lifecycleConn369 struct {
 net.Conn
 entered chan struct{}
 writeOnce sync.Once
 writes atomic.Int32
 closes atomic.Int32
}
func(c *lifecycleConn369) Write(b []byte)(int,error){
 c.writes.Add(1);c.writeOnce.Do(func(){close(c.entered)})
 return c.Conn.Write(b)
}
func(c *lifecycleConn369) Close()error{c.closes.Add(1);return c.Conn.Close()}

// Public SOCKS5 handshake and an authenticated, bound UDP association.
func lifecycleAssociation369(t *testing.T,p *Proxy)(net.Conn,*net.UDPConn,*net.UDPAddr){
 t.Helper()
 ctl,e:=net.Dial("tcp",net.JoinHostPort("127.0.0.1",strconv.Itoa(p.Port())));if e!=nil{t.Fatal(e)}
 t.Cleanup(func(){_ = ctl.Close()})
 _=ctl.SetDeadline(time.Now().Add(2*time.Second))
 send:=func(b []byte){t.Helper();if e:=writeAll(ctl,b);e!=nil{t.Fatal(e)}}
 receive:=func(n int)[]byte{t.Helper();b:=make([]byte,n);if _,e:=io.ReadFull(ctl,b);e!=nil{t.Fatal(e)};return b}
 send([]byte{5,1,2});if b:=receive(2);b[0]!=5||b[1]!=2{t.Fatal("auth method")}
 send([]byte{1,1,'u',1,'p'});if b:=receive(2);b[0]!=1||b[1]!=0{t.Fatal("auth")}
 u,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:net.IPv4(127,0,0,1)});if e!=nil{t.Fatal(e)}
 t.Cleanup(func(){_ = u.Close()})
 req:=append([]byte{5,3,0},numericWire(u.LocalAddr())...)
 send(req)
 if b:=receive(3);b[0]!=5||b[1]!=0||b[2]!=0{t.Fatal("associate")}
 dst,e:=readAddress(ctl);if e!=nil||dst.host!="127.0.0.1"{t.Fatal("relay",e)}
 return ctl,u,&net.UDPAddr{IP:net.ParseIP(dst.host),Port:dst.port}
}
func lifecycleSend369(t *testing.T,u *net.UDPConn,r *net.UDPAddr,port int){
 t.Helper();frame:=[]byte{0,0,0,1,10,77,0,2,byte(port>>8),byte(port),0x51}
 if _,e:=u.WriteToUDP(frame,r);e!=nil{t.Fatal(e)}
}
func lifecycleWait369(t *testing.T,ch <-chan struct{},label string){
 t.Helper();select{case <-ch:case <-time.After(3*time.Second):t.Fatal(label)}
}
func TestUDP369StopRegisteredWrite(t *testing.T){
 for _,controllerEOF:=range []bool{false,true}{
  t.Run(map[bool]string{false:"proxy_close",true:"controller_eof"}[controllerEOF],func(t *testing.T){
   a,b:=net.Pipe();defer b.Close()
   remote:=&lifecycleConn369{Conn:a,entered:make(chan struct{})}
   p,e:=NewProxy(lifecycleDial369(func(context.Context,string,string)(net.Conn,error){return remote,nil}),"u","p");if e!=nil{t.Fatal(e)}
   ctl,u,relay:=lifecycleAssociation369(t,p)
   lifecycleSend369(t,u,relay,9000);lifecycleWait369(t,remote.entered,"write not entered")
   done:=make(chan struct{})
   if controllerEOF{_ = ctl.Close()}
   go func(){p.Close();close(done)}()
   lifecycleWait369(t,done,"stop waited for 8s write deadline")
   if remote.closes.Load()!=1{t.Fatalf("remote closes=%d",remote.closes.Load())}
   p.Close()
   if remote.closes.Load()!=1{t.Fatal("duplicate close")}
  })
 }
}
func TestUDP369RejectLateDial(t *testing.T){
 a,b:=net.Pipe();defer b.Close()
 remote:=&lifecycleConn369{Conn:a,entered:make(chan struct{})}
 entered,canceled,release:=make(chan struct{}),make(chan struct{}),make(chan struct{})
 p,e:=NewProxy(lifecycleDial369(func(ctx context.Context,_ string,_ string)(net.Conn,error){
  close(entered);<-ctx.Done();close(canceled);<-release;return remote,nil
 }),"u","p");if e!=nil{t.Fatal(e)}
 _,u,relay:=lifecycleAssociation369(t,p)
 lifecycleSend369(t,u,relay,9000);lifecycleWait369(t,entered,"dial not entered")
 done:=make(chan struct{});go func(){p.Close();close(done)}()
 lifecycleWait369(t,canceled,"dial context not canceled")
 close(release);lifecycleWait369(t,done,"late dial was not joined")
 if remote.writes.Load()!=0||remote.closes.Load()!=1{t.Fatalf("late endpoint writes=%d closes=%d",remote.writes.Load(),remote.closes.Load())}
}

func TestUDP369IdleState(t *testing.T){
 base:=time.Now()
 f:=&packetFlow{lastActivity:base}
 f.writing=true
 retire,wait:=f.expire369(base.Add(udpIdleTimeout))
 if retire||wait==nil{t.Fatal("expiry must wait for in-flight write")}
 if !f.completeWrite369(1,1,nil,base.Add(udpIdleTimeout)){t.Fatal("successful write")}
 select{case <-wait:default:t.Fatal("write completion did not wake expiry")}
 if f.writing||f.writeDone!=nil||f.retiring{t.Fatal("bad completion state")}
 if retire,wait=f.expire369(base.Add(2*udpIdleTimeout-time.Nanosecond));retire||wait!=nil{t.Fatal("premature retirement")}
 if retire,wait=f.expire369(base.Add(2*udpIdleTimeout));!retire||wait!=nil{t.Fatal("exact idle boundary not retired")}
 for _,tc:=range []struct{n,want int;err error;ok bool}{{0,0,nil,true},{1,2,nil,false},{1,1,io.ErrClosedPipe,false}}{
  f=&packetFlow{lastActivity:base,writing:true}
  _,wait=f.expire369(base.Add(udpIdleTimeout))
  now:=base.Add(udpIdleTimeout)
  if ok:=f.completeWrite369(tc.n,tc.want,tc.err,now);ok!=tc.ok{t.Fatal("write classification")}
  select{case <-wait:default:t.Fatal("completion did not wake timeout")}
  if tc.ok&&(!f.lastActivity.Equal(now)||f.retiring){t.Fatal("zero length valid UDP not counted")}
  if !tc.ok&&(!f.lastActivity.Equal(base)||!f.retiring){t.Fatal("failed/partial write revived flow")}
 }
}
func TestUDP369SendOnly(t *testing.T){
 if os.Getenv("OBHODUS_369_LONG")!="1"{t.Skip("opt in to real 106s deadline proof")}
 server,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:net.IPv4(127,0,0,1)});if e!=nil{t.Fatal(e)}
 defer server.Close()
 var calls atomic.Int32
 p,e:=NewProxy(lifecycleDial369(func(ctx context.Context,n,a string)(net.Conn,error){
  calls.Add(1);return (&net.Dialer{}).DialContext(ctx,"udp4",server.LocalAddr().String())
 }),"u","p");if e!=nil{t.Fatal(e)}
 defer p.Close()
 _,u,relay:=lifecycleAssociation369(t,p)
 var source string
 readPacket:=func()string{
  t.Helper();lifecycleSend369(t,u,relay,9000)
  _=server.SetReadDeadline(time.Now().Add(2*time.Second))
  b:=make([]byte,8);n,from,e:=server.ReadFromUDP(b)
  if e!=nil||n!=1||b[0]!=0x51{t.Fatal("send-only packet lost",e,n)}
  return from.String()
 }
 for i:=0;i<=70;i++{
  got:=readPacket()
  if i==0{source=got}else if got!=source{t.Fatal("active send-only flow changed source",i,got)}
  if calls.Load()!=1{t.Fatal("active send-only flow redialed",i,calls.Load())}
  if i!=70{time.Sleep(time.Second)}
 }
 // No traffic for one full idle period plus scheduling tolerance.
 time.Sleep(udpIdleTimeout+time.Second)
 _=readPacket()
 if calls.Load()!=2{t.Fatal("truly idle flow did not expire",calls.Load())}
}
