package awglab

import (
 "context"
 "fmt"
 "net"
 "os"
 "sync/atomic"
 "testing"
 "time"
)

// Local ephemeral encrypted sessions only: no user profile, keys or endpoint.
func TestUDP369EncryptedSendOnly(t *testing.T){
 if os.Getenv("OBHODUS_369_LONG")!="1"{t.Skip("opt in to real deadline proof")}
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
 aKey,aPub:=testPair(t);bKey,bPub:=testPair(t)
 extra:="jc=2\njmin=32\njmax=64\ns1=7\ns2=11\nh1=101\nh2=102\nh3=103\nh4=104\n"
 b,bb:=newFixture(t,ctx,"10.77.0.2",fmt.Sprintf("private_key=%s\nlisten_port=0\n%spublic_key=%s\nallowed_ip=10.77.0.1/32\n",bKey,extra,aPub))
 a,_:=newFixture(t,ctx,"10.77.0.1",fmt.Sprintf("private_key=%s\n%spublic_key=%s\nendpoint=127.0.0.1:%d\nallowed_ip=10.77.0.2/32\n",aKey,extra,bPub,bb.port.Load()))
 server,e:=b.net.ListenUDP(&net.UDPAddr{IP:net.IPv4(10,77,0,2),Port:9000});if e!=nil{t.Fatal(e)}
 defer server.Close()
 var calls atomic.Int32
 p,e:=NewProxy(lifecycleDial369(func(ctx context.Context,n,d string)(net.Conn,error){calls.Add(1);return a.DialContext(ctx,n,d)}),"u","p");if e!=nil{t.Fatal(e)}
 defer p.Close()
 _,u,relay:=lifecycleAssociation369(t,p)
 var source string
 readPacket:=func()string{
  t.Helper();lifecycleSend369(t,u,relay,9000)
  _=server.SetReadDeadline(time.Now().Add(5*time.Second))
  b:=make([]byte,8);n,from,e:=server.ReadFrom(b)
  if e!=nil||n!=1||b[0]!=0x51{t.Fatal("encrypted send-only packet lost",e,n)}
  return from.String()
 }
 for i:=0;i<=38;i++{
  got:=readPacket()
  if i==0{source=got}else if got!=source{t.Fatal("encrypted active flow changed source",i,got)}
  if calls.Load()!=1{t.Fatal("encrypted active flow redialed",i,calls.Load())}
  if i!=38{time.Sleep(time.Second)}
 }
 time.Sleep(udpIdleTimeout+2*time.Second)
 _=readPacket()
 if calls.Load()!=2{t.Fatal("encrypted idle flow did not expire",calls.Load())}
}
