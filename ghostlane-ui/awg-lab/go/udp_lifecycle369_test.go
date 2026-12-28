package awglab

import (
 "context"
 "io"
 "net"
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
