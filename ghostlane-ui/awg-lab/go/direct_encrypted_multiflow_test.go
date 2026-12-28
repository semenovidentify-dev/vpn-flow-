//go:build linux || android

package awglab

import (
 "bytes"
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

// All encrypted traffic runs between synthetic peers over localhost UDP.
// Both sides are software TUNs so queued plaintext ownership is exercised
// inside the real AWG send/receive routines, without a privileged TUN device.
func TestDirectAWGEncryptedMultiFlowReconnect(t *testing.T) {
 for round:=0;round<2;round++ {
  t.Run(fmt.Sprintf("generation-%d",round),func(t *testing.T){
   ctx,cancel:=context.WithTimeout(context.Background(),30*time.Second)
   defer cancel()
   aKey,aPub:=testPair(t);bKey,bPub:=testPair(t)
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
    select{case <-ctx.Done():t.Fatal("authenticated handshake missing");case <-time.After(20*time.Millisecond):}
   }
   if !a.Running()||!b.Running()||a.ReceivedBytes()!=0||b.ReceivedBytes()!=0{t.Fatal("handshake mistaken for IP payload")}

   // Two independent TCP streams and two UDP endpoints per address family,
   // started together so AWG's worker queues carry different payloads.
   const perFamily=2
   const workers=2*perFamily*2
   result:=make(chan error,workers*2)
   clients:=make([]func()error,0,workers)
   for family,ip:=range []string{"10.77.0.2","fd77::2"}{
    for i:=0;i<perFamily;i++{
     id:=round*100+family*10+i
     port:=8100+i
     ln,e:=bStack.ListenTCP(&net.TCPAddr{IP:net.ParseIP(ip),Port:port});if e!=nil{t.Fatal(e)}
     defer ln.Close()
     go func(l net.Listener){ result<-encryptedTCPEcho(l) }(ln)
     dest:=net.JoinHostPort(ip,fmt.Sprint(port))
     clients=append(clients,func()error{return encryptedTCPClient(ctx,aStack,dest,id)})

     server,e:=bStack.ListenUDP(&net.UDPAddr{IP:net.ParseIP(ip),Port:port});if e!=nil{t.Fatal(e)}
     defer server.Close()
     go func(c net.PacketConn){result<-encryptedUDPEcho(c)}(server)
     clients=append(clients,func()error{return encryptedUDPClient(ctx,aStack,dest,id)})
    }
   }
   startGate:=make(chan struct{})
   for _,client:=range clients{go func(f func()error){<-startGate;result<-f()}(client)}
   close(startGate)
   for i:=0;i<workers*2;i++{
    select{
    case e:=<-result:if e!=nil{t.Fatal(e)}
    case <-ctx.Done():t.Fatal("encrypted concurrent fixture timed out")
    }
   }
   if a.SentBytes()==0||a.ReceivedBytes()==0||b.SentBytes()==0||b.ReceivedBytes()==0{t.Fatal("missing actual encrypted data-path counters")}
   a.Close();b.Close();a.Close();b.Close()
   for _,d:=range []*DirectSession{a,b}{
    if d.Running()||d.HandshakeMillis()!=0||d.SentBytes()!=0||d.ReceivedBytes()!=0{t.Fatal("closed generation still reports proof")}
   }
  })
 }
}

// Fill pattern depends on stream, sequence, and offset; any stale/aliased
// packet carrying another flow or earlier sequence must fail the equality.
func encryptedPattern(buf []byte,id,seq int){
 for i:=range buf{buf[i]=byte((id*23+seq*71+i*13+i/251)%251)}
}
func encryptedPoison(buf []byte){for i:=range buf{buf[i]=0xFF}}

const encryptedTCPChunks=96
const encryptedTCPChunkSize=4096
const encryptedUDPCount=24

func encryptedTCPEcho(l net.Listener)error{
 c,e:=l.Accept();if e!=nil{return e};defer c.Close()
 c.SetDeadline(time.Now().Add(12*time.Second))
 scratch:=make([]byte,3137)
 remaining:=encryptedTCPChunks*encryptedTCPChunkSize
 for remaining>0{
  n:=len(scratch);if n>remaining{n=remaining}
  if _,e=io.ReadFull(c,scratch[:n]);e!=nil{return e}
  if e=writeAll(c,scratch[:n]);e!=nil{return e}
  // Immediate caller reuse after Write must not poison data still queued
  // inside the gVisor netstack or encrypted TUN/peer buffers.
  encryptedPoison(scratch)
  remaining-=n
 }
 return nil
}

func encryptedTCPClient(ctx context.Context,s *netstack.Net,dest string,id int)error{
 c,e:=s.DialContext(ctx,"tcp",dest);if e!=nil{return e};defer c.Close()
 c.SetDeadline(time.Now().Add(12*time.Second))
 writing:=make(chan error,1)
 go func(){
  scratch:=make([]byte,encryptedTCPChunkSize)
  for seq:=0;seq<encryptedTCPChunks;seq++{
   encryptedPattern(scratch,id,seq)
   if e:=writeAll(c,scratch);e!=nil{writing<-e;return}
   encryptedPoison(scratch)
  }
  writing<-nil
 }()
 got:=make([]byte,encryptedTCPChunkSize)
 want:=make([]byte,encryptedTCPChunkSize)
 for seq:=0;seq<encryptedTCPChunks;seq++{
  if _,e=io.ReadFull(c,got);e!=nil{c.Close();<-writing;return e}
  encryptedPattern(want,id,seq)
  if !bytes.Equal(got,want){c.Close();<-writing;return fmt.Errorf("TCP queued buffer corruption flow=%d seq=%d",id,seq)}
 }
 return <-writing
}

func encryptedUDPEcho(c net.PacketConn)error{
 c.SetDeadline(time.Now().Add(12*time.Second))
 scratch:=make([]byte,1280)
 for seq:=0;seq<encryptedUDPCount;seq++{
  n,addr,e:=c.ReadFrom(scratch);if e!=nil{return e}
  count,e:=c.WriteTo(scratch[:n],addr);if e!=nil{return e}
  if count!=n{return io.ErrShortWrite}
  encryptedPoison(scratch)
 }
 return nil
}

func encryptedUDPClient(ctx context.Context,s *netstack.Net,dest string,id int)error{
 c,e:=s.DialContext(ctx,"udp",dest);if e!=nil{return e};defer c.Close()
 c.SetDeadline(time.Now().Add(12*time.Second))
 scratch:=make([]byte,1280)
 want:=make([]byte,1280)
 sizes:=[]int{1,1200,17,896,64,1001}
 for seq:=0;seq<encryptedUDPCount;seq++{
  n:=sizes[seq%len(sizes)]
  encryptedPattern(scratch[:n],id,seq)
  count,e:=c.Write(scratch[:n]);if e!=nil{return e}
  if count!=n{return io.ErrShortWrite}
  encryptedPoison(scratch)
  count,e=c.Read(scratch);if e!=nil{return e}
  encryptedPattern(want[:n],id,seq)
  if count!=n||!bytes.Equal(scratch[:count],want[:n]){return fmt.Errorf("UDP queued buffer corruption flow=%d seq=%d got=%d want=%d",id,seq,count,n)}
 }
 return nil
}
