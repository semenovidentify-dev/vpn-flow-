//go:build linux || android

package awglab

import (
 "context"
 "fmt"
 "io"
 "net"
 "net/netip"
 "testing"
 "time"

 "github.com/amnezia-vpn/amneziawg-go/v3/conn"
 "github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
)

// Both ends use the existing software TUN test seam. The encrypted transport
// remains loopback IPv4; carrying IPv6 inside it tests the dual-stack data path
// without requiring an external IPv6 route or physical TUN privilege.
func TestDirectAWGDualStackPayloadFixture(t *testing.T) {
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second)
 defer cancel()

 aKey,aPub:=testPair(t)
 bKey,bPub:=testPair(t)
 start:=func(v4,v6,conf string)(*DirectSession,*netstack.Net,*testBind){
  t.Helper()
  key,e:=directPeerKey(conf);if e!=nil{t.Fatal(e)}
  raw,stack,e:=netstack.CreateNetTUN([]netip.Addr{netip.MustParseAddr(v4),netip.MustParseAddr(v6)},nil,1280);if e!=nil{t.Fatal(e)}
  local:=&testBind{Bind:conn.NewDefaultBind()}
  gate,e:=NewProtectedBind(local,func(b conn.Bind)error{
   if b!=local{return fmt.Errorf("unexpected fixture bind")}
   return nil
  });if e!=nil{raw.Close();t.Fatal(e)}
  d,e:=newDirectSessionFromTun(raw,conf,key,gate);if e!=nil{t.Fatal(e)}
  t.Cleanup(d.Close)
  return d,stack,local
 }
 b,bStack,bb:=start("10.77.0.2","fd77::2",fmt.Sprintf("private_key=%s\nlisten_port=0\npublic_key=%s\nallowed_ip=10.77.0.1/32\nallowed_ip=fd77::1/128\n",bKey,aPub))
 p:=bb.port.Load();if p==0{t.Fatal("no fixture peer port")}
 a,aStack,_:=start("10.77.0.1","fd77::1",fmt.Sprintf("private_key=%s\npublic_key=%s\nendpoint=127.0.0.1:%d\nallowed_ip=10.77.0.2/32\nallowed_ip=fd77::2/128\n",aKey,bPub,p))
 for a.HandshakeMillis()==0{
  select{case <-ctx.Done():t.Fatal("dual-stack authenticated handshake missing");case <-time.After(20*time.Millisecond):}
 }
 if !a.Running()||!b.Running()||a.ReceivedBytes()!=0||b.ReceivedBytes()!=0{t.Fatal("handshake mistaken for IP payload")}
 for _,ip:=range []string{"10.77.0.2","fd77::2"}{
  t.Run(ip,func(t *testing.T){
   listener,e:=bStack.ListenTCP(&net.TCPAddr{IP:net.ParseIP(ip),Port:8085});if e!=nil{t.Fatal(e)}
   defer listener.Close()
   payload:="dual-stack authenticated echo: "+ip
   result:=make(chan error,1)
   go func(){
    c,e:=listener.Accept();if e!=nil{result<-e;return};defer c.Close()
    c.SetDeadline(time.Now().Add(5*time.Second))
    buf:=make([]byte,len(payload));_,e=io.ReadFull(c,buf);if e==nil{_,e=c.Write(buf)};result<-e
   }()
   aTx,aRx,bTx,bRx:=a.SentBytes(),a.ReceivedBytes(),b.SentBytes(),b.ReceivedBytes()
   tc,e:=aStack.DialContext(ctx,"tcp",net.JoinHostPort(ip,"8085"));if e!=nil{t.Fatal(e)}
   defer tc.Close();tc.SetDeadline(time.Now().Add(5*time.Second))
   if _,e=tc.Write([]byte(payload));e!=nil{t.Fatal(e)}
   got:=make([]byte,len(payload));if _,e=io.ReadFull(tc,got);e!=nil||string(got)!=payload{t.Fatal("wrong authenticated IP payload",e)}
   if e=<-result;e!=nil{t.Fatal(e)}
   // Delivery is visible to userspace before Write's atomic count is updated.
   // Give scheduling a bounded chance; no network retries or extra packets.
   deadline:=time.Now().Add(time.Second)
   for a.SentBytes()<=aTx||a.ReceivedBytes()<=aRx||b.SentBytes()<=bTx||b.ReceivedBytes()<=bRx{
    if time.Now().After(deadline){t.Fatal("missing direct TUN counters for "+ip)}
    time.Sleep(time.Millisecond)
   }
  })
 }
 a.Close();b.Close()
 for _,d:=range []*DirectSession{a,b}{
  if d.Running()||d.HandshakeMillis()!=0||d.SentBytes()!=0||d.ReceivedBytes()!=0{t.Fatal("closed device reports proof")}
 }
}
