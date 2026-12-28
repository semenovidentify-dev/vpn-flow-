package awglab
import (
 "context"
 "crypto/rand"
 "encoding/hex"
 "errors"
 "fmt"
 "io"
 "net"
 "net/netip"
 "sync/atomic"
 "testing"
 "time"

 "github.com/amnezia-vpn/amneziawg-go/v3/conn"
 "golang.org/x/crypto/curve25519"
)
type mockBind struct {
 conn.Bind
 opened,closed int
}
func (m *mockBind) Open(uint16)([]conn.ReceiveFunc,uint16,error) {
 m.opened++
 return []conn.ReceiveFunc{func([][]byte,[]int,[]conn.Endpoint)(int,error){return 0,net.ErrClosed}},31337,nil
}
func(m *mockBind) Close()error{m.closed++;return nil}
func TestProtectionGate(t *testing.T){
 m:= &mockBind{}
 p,_:=NewProtectedBind(m,func(conn.Bind) error{return errors.New("no consent")})
 f,port,err:=p.Open(0)
 if err==nil||port!=0||len(f)!=0||m.closed!=1{t.Fatal("unprotected sockets escaped")}
 var calls int
 p,_=NewProtectedBind(m,func(conn.Bind)error{calls++;return nil})
 for i:=0;i<2;i++{ f,_,err=p.Open(0);if err!=nil||len(f)!=1{t.Fatal("open after protection")};p.Close() }
 if calls!=2{t.Fatal("rebind did not reprotect")}
 if _,err:=NewProtectedBind(m,nil);err==nil{t.Fatal("nil protection accepted")}
}

// Software-only fixture: two endpoints within this process, never send a
// packet to a non-loopback physical endpoint. The addresses inside the
// encrypted tunnel are IPs reserved for this ephemeral test stack.
type testBind struct {
 conn.Bind
 port atomic.Uint32
}
func (b *testBind) Open(p uint16)([]conn.ReceiveFunc,uint16,error){
 f,port,err:=b.Bind.Open(p)
 if err==nil {b.port.Store(uint32(port))}
 return f,port,err
}
func(b *testBind) Send(bufs [][]byte,ep conn.Endpoint)error{
 if !ep.DstIP().IsLoopback(){return errors.New("fixture may only use loopback")}
 return b.Bind.Send(bufs,ep)
}
func(b *testBind) ParseEndpoint(s string)(conn.Endpoint,error){
 ep,err:=b.Bind.ParseEndpoint(s)
 if err==nil&&!ep.DstIP().IsLoopback(){return nil,errors.New("fixture endpoint not loopback")}
 return ep,err
}
func testPair(t *testing.T)(private,public string){
 t.Helper()
 n:=make([]byte,32); if _,e:=rand.Read(n);e!=nil{t.Fatal(e)}
 pub,e:=curve25519.X25519(n,curve25519.Basepoint);if e!=nil{t.Fatal(e)}
 return hex.EncodeToString(n),hex.EncodeToString(pub)
}
func newFixture(t *testing.T,ctx context.Context,ip,uapi string)(*Session,*testBind){
 t.Helper()
 local:= &testBind{Bind:conn.NewDefaultBind()}
 gate,e:=NewProtectedBind(local,func(b conn.Bind)error{
   if b!=local{return errors.New("fixture bind mismatch")}
   return nil
 });if e!=nil{t.Fatal(e)}
 s,e:=NewSession(ctx,NetstackConfig{Addresses:[]netip.Addr{netip.MustParseAddr(ip)},MTU:1280,UAPI:uapi},gate)
 if e!=nil{t.Fatal(e)}
 t.Cleanup(s.Close)
 return s,local
}
func TestPinnedAWGNetstackTCPUDP(t *testing.T){
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
 aKey,aPub:=testPair(t);bKey,bPub:=testPair(t)
 // Nondefault AWG-compatible header IDs/padding, deliberately synthetic.
 // Same parameters on both endpoints, no server or account involved.
 extra:="jc=2\njmin=32\njmax=64\ns1=7\ns2=11\nh1=101\nh2=102\nh3=103\nh4=104\n"
 b,bb:=newFixture(t,ctx,"10.77.0.2",fmt.Sprintf("private_key=%s\nlisten_port=0\n%spublic_key=%s\nallowed_ip=10.77.0.1/32\n",bKey,extra,aPub))
 p:=bb.port.Load();if p==0{t.Fatal("no local listen port")}
 a,_:=newFixture(t,ctx,"10.77.0.1",fmt.Sprintf("private_key=%s\n%spublic_key=%s\nendpoint=127.0.0.1:%d\nallowed_ip=10.77.0.2/32\n",aKey,extra,bPub,p))
 tcp,e:=b.net.ListenTCP(&net.TCPAddr{IP:net.IPv4(10,77,0,2),Port:8080});if e!=nil{t.Fatal(e)}
 defer tcp.Close()
 const payload="local encrypted TCP/UDP fixture"
 done:=make(chan error,1)
 go func(){
  c,e:=tcp.Accept();if e!=nil{done<-e;return};defer c.Close()
  c.SetDeadline(time.Now().Add(5*time.Second))
  buf:=make([]byte,len(payload));_,e=io.ReadFull(c,buf);if e==nil{_,e=c.Write(buf)};done<-e
 }()
 tc,e:=a.DialContext(ctx,"tcp","10.77.0.2:8080");if e!=nil{t.Fatal(e)};defer tc.Close()
 tc.SetDeadline(time.Now().Add(5*time.Second))
 if _,e=tc.Write([]byte(payload));e!=nil{t.Fatal(e)}
 got:=make([]byte,len(payload));if _,e=io.ReadFull(tc,got);e!=nil||string(got)!=payload{t.Fatal("TCP payload mismatch",e)}
 if e=<-done;e!=nil{t.Fatal(e)}
 u,e:=b.net.ListenUDP(&net.UDPAddr{IP:net.IPv4(10,77,0,2),Port:8081});if e!=nil{t.Fatal(e)}
 defer u.Close(); u.SetDeadline(time.Now().Add(5*time.Second))
 go func(){
  buf:=make([]byte,256);n,addr,e:=u.ReadFrom(buf);if e==nil{_,e=u.WriteTo(buf[:n],addr)};done<-e
 }()
 uc,e:=a.DialContext(ctx,"udp","10.77.0.2:8081");if e!=nil{t.Fatal(e)}
 defer uc.Close();uc.SetDeadline(time.Now().Add(5*time.Second))
 if _,e=uc.Write([]byte(payload));e!=nil{t.Fatal(e)}
 got=make([]byte,256);n,e:=uc.Read(got)
 if e!=nil||string(got[:n])!=payload{t.Fatal("UDP payload mismatch",e)}
 if e=<-done;e!=nil{t.Fatal(e)}
 testProxyOverAWG(t,a,b)
 a.Close();a.Close()
 if _,e=a.DialContext(ctx,"tcp","10.77.0.2:8080");!errors.Is(e,net.ErrClosed){t.Fatal("stopped session remained available")}
}
func TestRoutingMatrix(t *testing.T){
 i:=Inputs{Network:LTE,RTCEnabled:true,LTEOnly:true,AWGSelected:true,AWGReady:true,YouTube:true}
 if Choose(i)!=(Plan{RTC,YTSuspended}){t.Fatal("LTE selected wrong transport")}
 i.Network=WiFi
 if Choose(i)!=(Plan{AWG,YTSplitUnverified}){t.Fatal("WiFi AWG not selected")}
 i.AWGReady=false
 if Choose(i).Engine!=Hold{t.Fatal("missing AWG fell back")}
 i.AWGReady=true;i.SelectedEngineFailed=true
 if Choose(i).Engine!=Hold{t.Fatal("failed AWG fell back")}
 i.SelectedEngineFailed=false;i.ForeignVPN=true
 if Choose(i).Engine!=None{t.Fatal("foreign VPN conflict")}
 i.ForeignVPN=false;i.AWGSelected=false
 if Choose(i)!=(Plan{YTLocal,YTActive}){t.Fatal("local YT not restored")}
 i.YouTube=false
 if Choose(i).Engine!=None{t.Fatal("LTE only on WiFi started RTC")}
 for _,network:=range []Physical{NoNetwork,LTE,WiFi}{
  for b:=0;b<64;b++{
   p:=Choose(Inputs{Network:network,ForeignVPN:b&1!=0,RTCEnabled:b&2!=0,LTEOnly:b&4!=0,AWGSelected:b&8!=0,AWGReady:b&16!=0,YouTube:b&32!=0})
   if (network!=WiFi&&p.Engine==AWG)||(network!=WiFi&&p.Engine==YTLocal){t.Fatal("invalid transport")}
   if b&1!=0&&p.Engine!=None{t.Fatal("foreign owner should block")}
  }
 }
}
