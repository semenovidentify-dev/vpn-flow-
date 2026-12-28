package awglab
import(
 "bytes"
 "context"
 "encoding/binary"
 "io"
 "net"
 "sync/atomic"
 "testing"
 "time"
)
func authFixture(t *testing.T,port int,pass string)(net.Conn,bool){
 t.Helper();c,e:=net.Dial("tcp",net.JoinHostPort("127.0.0.1",itoa(port)));if e!=nil{t.Fatal(e)}
 c.SetDeadline(time.Now().Add(5*time.Second))
 if e=writeAll(c,[]byte{5,2,0,2});e!=nil{t.Fatal(e)}
 r,e:=readFull(c,2);if e!=nil||r[0]!=5||r[1]!=2{t.Fatal("SOCKS auth negotiation")}
 u:=[]byte("fixture-user");pw:=[]byte(pass)
 q:=append([]byte{1,byte(len(u))},u...);q=append(q,byte(len(pw)));q=append(q,pw...)
 if e=writeAll(c,q);e!=nil{t.Fatal(e)}
 r,e=readFull(c,2);if e!=nil{t.Fatal(e)}
 return c,r[0]==1&&r[1]==0
}
func itoa(n int)string{
 if n==0{return "0"}
 var b [20]byte;i:=len(b)
 for n>0{i--;b[i]=byte(n%10)+'0';n/=10}
 return string(b[i:])
}
func requestFixture(t *testing.T,c net.Conn,cmd byte,ip net.IP,port int)(byte,socksAddress){
 t.Helper()
 wire:=numericWire(&net.UDPAddr{IP:ip,Port:port})
 if e:=writeAll(c,append([]byte{5,cmd,0},wire...));e!=nil{t.Fatal(e)}
 h,e:=readFull(c,3);if e!=nil||h[0]!=5||h[2]!=0{t.Fatal("bad SOCKS reply",e)}
 a,e:=readAddress(c);if e!=nil{t.Fatal(e)}
 return h[1],a
}
type countingUdpDialer struct{session *Session;udpDials atomic.Int64}
func(d *countingUdpDialer)DialContext(ctx context.Context,network,addr string)(net.Conn,error){
 if network=="udp"{d.udpDials.Add(1)}
 return d.session.DialContext(ctx,network,addr)
}
func testProxyOverAWG(t *testing.T,a *Session,b *Session){
 t.Helper()
 dialer:=&countingUdpDialer{session:a}
 p,e:=NewProxy(dialer,"fixture-user","fixture-password");if e!=nil{t.Fatal(e)};defer p.Close()
 if p.ReceivedBytes()!=0{t.Fatal("new native admission counter is nonzero")}
 unauth,ok:=authFixture(t,p.Port(),"wrong-password");unauth.Close();if ok{t.Fatal("bad credentials accepted")}
 ctl,ok:=authFixture(t,p.Port(),"fixture-password");if !ok{t.Fatal("valid credentials refused")}
 status,_:=requestFixture(t,ctl,3,net.IPv4(127,0,0,1),0)
 if status==0{t.Fatal("UDP associate admitted unspecified socket port")}
 ctl.Close()
 if p.ReceivedBytes()!=0{t.Fatal("rejected credentials/association fabricated traffic proof")}
 listener,e:=b.net.ListenTCP(&net.TCPAddr{IP:net.IPv4(10,77,0,2),Port:8082});if e!=nil{t.Fatal(e)}
 defer listener.Close()
 result:=make(chan error,1)
 const payload="authenticated through AWG"
 go func(){
  c,e:=listener.Accept();if e!=nil{result<-e;return};defer c.Close()
  c.SetDeadline(time.Now().Add(5*time.Second))
  x:=make([]byte,len(payload));_,e=io.ReadFull(c,x);if e==nil{_,e=c.Write(x)};result<-e
 }()
 tc,ok:=authFixture(t,p.Port(),"fixture-password");if !ok{t.Fatal("valid credentials refused")}
 defer tc.Close()
 status,_=requestFixture(t,tc,1,net.IPv4(10,77,0,2),8082)
 if status!=0{t.Fatal("SOCKS TCP connection refused")}
 if e=writeAll(tc,[]byte(payload));e!=nil{t.Fatal(e)}
 got,e:=readFull(tc,len(payload));if e!=nil||string(got)!=payload{t.Fatal("SOCKS TCP echo failed",e)}
 if e=<-result;e!=nil{t.Fatal(e)};tc.Close()
 if p.ReceivedBytes()!=uint64(len(payload)){t.Fatal("TCP admission counter mismatch",p.ReceivedBytes())}
 server,e:=b.net.ListenUDP(&net.UDPAddr{IP:net.IPv4(10,77,0,2),Port:8083});if e!=nil{t.Fatal(e)}
 defer server.Close();server.SetDeadline(time.Now().Add(5*time.Second))
 // Vary payload sizes on the same destination flow to exercise buffer reuse,
 // especially short packets immediately after long packets.
 udpPayloads:=[][]byte{bytes.Repeat([]byte{0x41},1200),{0x42},[]byte(payload),bytes.Repeat([]byte{0x43},512),{0x44,0x45}}
 go func(){
  buf:=make([]byte,1280)
  for range udpPayloads {
   n,from,e:=server.ReadFrom(buf);if e==nil{_,e=server.WriteTo(buf[:n],from)}
   if e!=nil{result<-e;return}
  }
  result<-nil
 }()
 u,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:net.IPv4(127,0,0,1)});if e!=nil{t.Fatal(e)}
 defer u.Close();u.SetDeadline(time.Now().Add(5*time.Second))
 ctl,ok=authFixture(t,p.Port(),"fixture-password");if !ok{t.Fatal("auth failed")}
 defer ctl.Close()
 status,dst:=requestFixture(t,ctl,3,net.IPv4(127,0,0,1),u.LocalAddr().(*net.UDPAddr).Port)
 if status!=0||dst.host!="127.0.0.1"{t.Fatal("UDP associate not loopback",status)}
 relay:=&net.UDPAddr{IP:net.ParseIP(dst.host),Port:dst.port}
 frame:=append([]byte{0,0,0,1,10,77,0,2},byte(8083>>8),byte(8083&255));frame=append(frame,[]byte(payload)...)
 // A different local UDP source port is not allowed, even with a valid frame.
 rogue,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:net.IPv4(127,0,0,1)});if e!=nil{t.Fatal(e)}
 rogue.SetDeadline(time.Now().Add(150*time.Millisecond))
 if _,e=rogue.WriteToUDP(frame,relay);e!=nil{t.Fatal(e)}
 buf:=make([]byte,256);if _,_,e=rogue.ReadFromUDP(buf);e==nil{t.Fatal("foreign UDP source accepted")}
 rogue.Close()
 buf=make([]byte,1500)
 wantReceived:=uint64(len(payload))
 header:=[]byte{0,0,0,1,10,77,0,2,byte(8083>>8),byte(8083&255)}
 // All three SOCKS address encodings spell the same legacy destination.
 // Domain literal first tests alias creation; mapped IPv6 and IPv4 must
 // reuse the same authenticated per-destination flow.
 requestWires:=[][]byte{
  fixtureDomainWire("10.77.0.2",8083),
  fixtureIPWire("::ffff:10.77.0.2",8083,true),
  fixtureIPWire("10.77.0.2",8083,false),
 }
 for i,udpPayload:=range udpPayloads{
  frame:=fixtureUDPFrame(requestWires[i%len(requestWires)],udpPayload)
  if _,e=u.WriteToUDP(frame,relay);e!=nil{t.Fatal(e)}
  n,_,e:=u.ReadFromUDP(buf);if e!=nil||n!=10+len(udpPayload){t.Fatal("SOCKS UDP echo failed",e,n)}
  if !bytes.Equal(buf[:10],header)||binary.BigEndian.Uint16(buf[8:10])!=8083||!bytes.Equal(buf[10:n],udpPayload){t.Fatal("UDP response mismatch")}
  wantReceived+=uint64(len(udpPayload))
 }
 if e=<-result;e!=nil{t.Fatal(e)}
 if dialer.udpDials.Load()!=1{t.Fatal("same legacy destination opened multiple UDP flows",dialer.udpDials.Load())}
 ctl.Close()
 p.Close() // joins relay goroutines, including last UDP payload accounting
 if p.ReceivedBytes()!=wantReceived{t.Fatal("AWG received bytes proof incorrect",p.ReceivedBytes())}
}
