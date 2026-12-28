//go:build linux || android

package awglab

import (
 "context"
 "errors"
 "fmt"
 "io"
 "net"
 "net/netip"
 "testing"
 "time"

 "github.com/amnezia-vpn/amneziawg-go/v3/conn"
 "github.com/amnezia-vpn/amneziawg-go/v3/tun"
 "github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
 "golang.org/x/sys/unix"
)

type stubWriteTun struct{tun.Device;n int;err error;seenOffset int;seen [][]byte}
func(t *stubWriteTun)Write(bufs [][]byte,offset int)(int,error){
 t.seen=bufs;t.seenOffset=offset;return t.n,t.err
}
func TestDirectTunCountOnlyActualWrites(t *testing.T){
 raw:=&stubWriteTun{n:0,err:errors.New("fail")}
 d:=&countedDirectTun{Device:raw}
 bufs:=[][]byte{{1,2,3},{4,5}}
 if n,e:=d.Write(bufs,1);n!=0||e==nil||d.received.Load()!=0{t.Fatal("failed write counted")}
 raw.n=2
 if n,e:=d.Write(bufs,1);n!=2||e==nil||d.received.Load()!=2{t.Fatal("partial accepted bytes not counted")}
 raw.n=3;raw.err=nil
 if n,e:=d.Write(bufs,1);n!=3||e!=nil||d.received.Load()!=5{t.Fatal("successful TUN bytes not counted")}
 if raw.seenOffset!=1||&raw.seen[0][0]!=&bufs[0][0]{t.Fatal("wrapper copied or changed TUN input")}
}
func TestDirectHandshakeParser(t *testing.T){
 for _,test:=range []struct{data string;want uint64}{
  {"rx_bytes=999\nlast_handshake_time_sec=0\nlast_handshake_time_nsec=0\n",0},
  {"last_handshake_time_sec=1234\nlast_handshake_time_nsec=567800000\nrx_bytes=0\n",1234567},
  {"last_handshake_time_sec=1\nlast_handshake_time_nsec=1000000000\n",0},
  {"last_handshake_time_sec=1\n",0},
  {"last_handshake_time_sec=1\nlast_handshake_time_sec=2\nlast_handshake_time_nsec=0\n",0},
  {"last_handshake_time_sec=18446744073709551615\nlast_handshake_time_nsec=0\n",0},
 }{if got:=directHandshakeMillis(test.data);got!=test.want{t.Fatalf("invalid handshake proof: %d != %d",got,test.want)}}
}
func TestDirectTunRejectsNonTunAndConsumesFD(t *testing.T){
 var fds [2]int
 if err:=unix.Pipe(fds[:]);err!=nil{t.Fatal(err)}
 defer unix.Close(fds[1])
 _,pub:=testPair(t)
 gate,e:=NewProtectedBind(conn.NewDefaultBind(),func(conn.Bind)error{return errors.New("must not reach bind")})
 if e!=nil{t.Fatal(e)}
 if d,e:=NewDirectSession(fds[0],"public_key="+pub+"\n",gate);e==nil||d!=nil{t.Fatal("accepted non-TUN socket")}
 if _,e=unix.FcntlInt(uintptr(fds[0]),unix.F_GETFD,0);!errors.Is(e,unix.EBADF){t.Fatal("native error did not consume detached FD",e)}
}

// Software-backed test seam proves the direct AWG device, handshake and
// counted TUN Write without real /dev/net/tun privileges or external peers.
// Only the test peer/network stack uses netstack; production constructor uses
// the detached Android TUN FD exclusively.
func TestDirectAWGHandshakeAndPayloadFixture(t *testing.T){
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
 aKey,aPub:=testPair(t);bKey,bPub:=testPair(t)
 b,bb:=newFixture(t,ctx,"10.77.0.2",fmt.Sprintf("private_key=%s\nlisten_port=0\npublic_key=%s\nallowed_ip=10.77.0.1/32\n",bKey,aPub))
 p:=bb.port.Load();if p==0{t.Fatal("no fixture peer port")}
 conf:=fmt.Sprintf("private_key=%s\npublic_key=%s\nendpoint=127.0.0.1:%d\nallowed_ip=10.77.0.2/32\n",aKey,bPub,p)
 key,e:=directPeerKey(conf);if e!=nil{t.Fatal(e)}
 raw,stack,e:=netstack.CreateNetTUN([]netip.Addr{netip.MustParseAddr("10.77.0.1")},nil,1280);if e!=nil{t.Fatal(e)}
 local:=&testBind{Bind:conn.NewDefaultBind()}
 gate,e:=NewProtectedBind(local,func(b conn.Bind)error{
  if b!=local{return errors.New("unexpected fixture bind")}
  return nil
 });if e!=nil{raw.Close();t.Fatal(e)}
 d,e:=newDirectSessionFromTun(raw,conf,key,gate);if e!=nil{t.Fatal(e)}
 defer d.Close()
 for d.HandshakeMillis()==0{
  select{case <-ctx.Done():t.Fatal("one-shot readiness handshake not confirmed");case <-time.After(20*time.Millisecond):}
 }
 if !d.Running()||d.ReceivedBytes()!=0{t.Fatal("unavailable path or handshake/keepalive falsely counted as IP payload")}
 listener,e:=b.net.ListenTCP(&net.TCPAddr{IP:net.IPv4(10,77,0,2),Port:8084});if e!=nil{t.Fatal(e)}
 defer listener.Close()
 const payload="direct authenticated fixture"
 result:=make(chan error,1)
 go func(){
  c,e:=listener.Accept();if e!=nil{result<-e;return};defer c.Close()
  c.SetDeadline(time.Now().Add(5*time.Second))
  buf:=make([]byte,len(payload));_,e=io.ReadFull(c,buf);if e==nil{_,e=c.Write(buf)};result<-e
 }()
 tc,e:=stack.DialContext(ctx,"tcp","10.77.0.2:8084");if e!=nil{t.Fatal(e)}
 defer tc.Close();tc.SetDeadline(time.Now().Add(5*time.Second))
 if _,e=tc.Write([]byte(payload));e!=nil{t.Fatal(e)}
 got:=make([]byte,len(payload));if _,e=io.ReadFull(tc,got);e!=nil||string(got)!=payload{t.Fatal("direct roundtrip mismatch",e)}
 if e=<-result;e!=nil{t.Fatal(e)}
 if d.ReceivedBytes()==0||d.SentBytes()==0{t.Fatal("actual TUN byte counters missing")}
 d.Close();d.Close()
 if d.Running()||d.HandshakeMillis()!=0||d.ReceivedBytes()!=0||d.SentBytes()!=0{t.Fatal("closed handle still reports proof")}
}
