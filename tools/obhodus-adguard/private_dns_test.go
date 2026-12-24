package server

import (
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"sync/atomic"
	"testing"
	"time"

	"github.com/openlibrecommunity/olcrtc/internal/udpwire"
)

func fakePrivateDNSReply(q []byte) []byte {
	if len(q)<17 { return nil }
	at:=12
	for at<len(q) && q[at]!=0 { at+=int(q[at])+1 }
	end:=at+5
	if end>len(q) { return nil }
	qtype:=binary.BigEndian.Uint16(q[at+1:at+3])
	rcode:=uint16(0)
	if len(q)>16 && string(q[13:16])=="ads" { rcode=3 }
	if len(q)>20 && string(q[13:20])=="private" { /* reply private IP below */ }
	reply:=make([]byte,12)
	copy(reply,q[:2])
	binary.BigEndian.PutUint16(reply[2:],0x8180|rcode)
	binary.BigEndian.PutUint16(reply[4:],1)
	reply=append(reply,q[12:end]...)
	if rcode==0 && qtype==1 {
		binary.BigEndian.PutUint16(reply[6:],1)
		ip:=[]byte{93,184,216,34}
		if len(q)>20 && string(q[13:20])=="private" {ip=[]byte{127,0,0,1}}
		reply=append(reply,0xc0,0x0c,0,1,0,1,0,0,0,60,0,4)
		reply=append(reply,ip...)
	}
	return reply
}

func serveFakePrivateDNS(t *testing.T) (stop func(), hits *atomic.Int64) {
	t.Helper()
	udp,err:=net.ListenPacket("udp4",privateDNSEndpoint);if err!=nil{t.Fatal(err)}
	tcp,err:=net.Listen("tcp4",privateDNSEndpoint);if err!=nil{udp.Close();t.Fatal(err)}
	hits=&atomic.Int64{}
	go func(){b:=make([]byte,4096);for{n,a,e:=udp.ReadFrom(b);if e!=nil{return};hits.Add(1);r:=fakePrivateDNSReply(b[:n]);if r!=nil{_,_=udp.WriteTo(r,a)}}}()
	go func(){for{c,e:=tcp.Accept();if e!=nil{return};go func(c net.Conn){defer c.Close();_ = c.SetDeadline(time.Now().Add(time.Second)); var h [2]byte;if _,e:=io.ReadFull(c,h[:]);e!=nil{return};n:=int(binary.BigEndian.Uint16(h[:]));if n<12||n>4096{return};b:=make([]byte,n);if _,e:=io.ReadFull(c,b);e!=nil{return};hits.Add(1);r:=fakePrivateDNSReply(b);if r==nil{return};binary.BigEndian.PutUint16(h[:],uint16(len(r)));_,_=c.Write(append(h[:],r...))}(c)}}()
	return func(){_ = udp.Close();_ = tcp.Close()},hits
}

func dnsProbe() []byte {
	return []byte{0x12,0x34,1,0,0,1,0,0,0,0,0,0,3,'a','d','s',4,'t','e','s','t',0,0,1,0,1}
}

func TestPrivateDNSPolicy(t *testing.T) {
	dir:=t.TempDir();uid:=uint32(os.Getuid())
	if privateDNSMarker(dir,"mtslink",uid){t.Fatal("enabled by default")}
	marker:=filepath.Join(dir,"enable-mtslink")
	if err:=os.WriteFile(marker,[]byte("1\n"),0644);err!=nil{t.Fatal(err)}
	if !privateDNSMarker(dir,"mtslink",uid){t.Fatal("opt-in lost")}
	if privateDNSMarker(dir,"ktalk",uid)||privateDNSMarker(dir,"dion",uid){t.Fatal("other carrier enabled")}
	if err:=os.Chmod(marker,0666);err!=nil{t.Fatal(err)}
	if privateDNSMarker(dir,"mtslink",uid){t.Fatal("writable marker accepted")}
	if err:=os.Remove(marker);err!=nil{t.Fatal(err)}
	if err:=os.Symlink(filepath.Join(dir,"enable-other"),marker);err!=nil{t.Fatal(err)}
	if privateDNSMarker(dir,"mtslink",uid){t.Fatal("symlink accepted")}
	for _,v:=range []struct{host string;port int;want bool}{
		{"1.1.1.1",53,true},{"::ffff:1.1.1.1",53,true},{"1.1.1.1",443,false},
		{"1.0.0.1",53,false},{"8.8.8.8",53,false},{"cloudflare-dns.com",53,false},
		{"127.0.0.1",53535,false},{"10.0.0.1",53,false},
	}{if isTunDNS(v.host,v.port)!=v.want{t.Fatalf("%v",v)}}
	stop,hits:=serveFakePrivateDNS(t)
	defer stop()
	ctx,cancel:=context.WithTimeout(context.Background(),4*time.Second);defer cancel()
	bootstrap:=&net.Resolver{PreferGo:true,Dial:func(context.Context,string,string)(net.Conn,error){return nil,errors.New("bootstrap stub")}}
	s:=&Server{privateEgressDNS:true,resolver:bootstrap,dnsServer:"8.8.8.8:53"}
	addrs,err:=s.targetAddrs(ctx,"ip4","ordinary.test.")
	if err!=nil||len(addrs)!=1||addrs[0]!=netip.MustParseAddr("93.184.216.34"){t.Fatalf("allowed lookup: %v %v",addrs,err)}
	if _,err=s.targetAddrs(ctx,"ip4","ads.test.");err==nil{t.Fatal("blocked name resolved")}
	if _,err=s.targetAddrs(ctx,"ip4","private.test.");!errors.Is(err,errBlockedTarget){t.Fatalf("private answer escaped guard: %v",err)}
	if s.dnsServer!="8.8.8.8:53"||s.resolver!=bootstrap{t.Fatal("bootstrap altered")}
	if _,err=s.targetAddrs(ctx,"ip4","127.0.0.1");!errors.Is(err,errBlockedTarget){t.Fatal("literal local target escaped guard")}
	tcp,err:=s.dialDirect(ctx,ConnectRequest{Addr:"1.1.1.1",Port:53});if err!=nil{t.Fatal(err)}
	q:=dnsProbe();var h [2]byte;binary.BigEndian.PutUint16(h[:],uint16(len(q)));_,_=tcp.Write(append(h[:],q...));_,err=io.ReadFull(tcp,h[:]);if err!=nil{t.Fatal(err)}
	r:=make([]byte,binary.BigEndian.Uint16(h[:]));_,err=io.ReadFull(tcp,r);tcp.Close();if err!=nil||binary.BigEndian.Uint16(r[2:])&15!=3{t.Fatal("TCP DNS not filtered")}
	endpoint:=udpwire.Endpoint{Host:"1.1.1.1",Port:53}
	target,err:=s.resolveUDPTarget(endpoint,false);if err!=nil{t.Fatal(err)}
	if target.host!="127.0.0.1"||target.endpoint.Port!=privateDNSPort||endpoint.Port!=53{t.Fatalf("UDP target %v",target)}
	udp,err:=s.dialUDPFlow(target);if err!=nil{t.Fatal(err)}
	_ = udp.SetDeadline(time.Now().Add(time.Second));_,_=udp.Write(q);buf:=make([]byte,4096);n,err:=udp.Read(buf);udp.Close()
	if err!=nil||n<12||binary.BigEndian.Uint16(buf[2:])&15!=3{t.Fatal("UDP DNS not filtered")}
	if x,err:=s.resolveUDPTarget(udpwire.Endpoint{Host:"8.8.8.8",Port:53},false);err!=nil||x.host!="8.8.8.8"{t.Fatalf("other DNS redirected: %v %v",x,err)}
	if x,err:=s.resolveUDPTarget(endpoint,true);err!=nil||x.host!="1.1.1.1"{t.Fatalf("upstream proxy path changed: %v %v",x,err)}
	s.privateEgressDNS=false
	if s.lookup()!=bootstrap{t.Fatal("disabled path modified")}
	if x,err:=s.resolveUDPTarget(endpoint,false);err!=nil||x.host!="1.1.1.1"{t.Fatalf("disabled path redirected: %v %v",x,err)}
	if hits.Load()<5{t.Fatalf("expected filtered requests, hits=%d",hits.Load())}
	s.privateEgressDNS=true
	stop()
	outage,cc:=context.WithTimeout(context.Background(),time.Second);defer cc()
	if _,err=s.targetAddrs(outage,"ip4","uncached.test.");err==nil{t.Fatal("unexpected unfiltered fallback")}
}
