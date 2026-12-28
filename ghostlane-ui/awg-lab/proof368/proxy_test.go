// SPDX-License-Identifier: Apache-2.0
// Tests run beside the unmodified proxy.go in a disposable module. All TCP
// and UDP sockets are loopback or inside an in-memory gVisor NIC. No keys.
package awglab

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"os"
	"runtime"
	"strconv"
	"sync"
	"sync/atomic"
	"syscall"
	"testing"
	"time"

	"github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
	"gvisor.dev/gvisor/pkg/tcpip/adapters/gonet"
)

type dialFn func(context.Context,string,string) (net.Conn,error)
func (d dialFn) DialContext(c context.Context,n,s string)(net.Conn,error){return d(c,n,s)}
func must(t testing.TB, e error){ t.Helper(); if e!=nil { t.Fatal(e) } }

var local = net.IPv4(127,0,0,1)
var host = netip.MustParseAddr("192.0.2.7")
func frame(port int, size int) []byte {
	p := make([]byte,10+size)
	copy(p,[]byte{0,0,0,1,192,0,2,7})
	binary.BigEndian.PutUint16(p[8:],uint16(port))
	for i:=10;i<len(p);i++{p[i]=byte(i)}
	return p
}

type link struct{ c net.Conn; u *net.UDPConn; relay *net.UDPAddr }
func dialControl(t testing.TB, p *Proxy, pass byte) (net.Conn,bool) {
	t.Helper()
	c,err:=net.DialTimeout("tcp4","127.0.0.1:"+strconv.Itoa(p.Port()),2*time.Second)
	must(t,err)
	must(t,c.SetDeadline(time.Now().Add(4*time.Second)))
	must(t,writeAll(c,[]byte{5,1,2}))
	m,err:=readFull(c,2);must(t,err)
	if !bytes.Equal(m,[]byte{5,2}){t.Fatal("authentication was not negotiated")}
	must(t,writeAll(c,[]byte{1,1,'t',1,pass}))
	m,err=readFull(c,2);must(t,err)
	return c,bytes.Equal(m,[]byte{1,0})
}
func associate(t testing.TB,p *Proxy) link {
	t.Helper()
	u,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:local});must(t,e)
	t.Cleanup(func(){u.Close()})
	c,ok:=dialControl(t,p,'p');if !ok{t.Fatal("authentication failed")}
	t.Cleanup(func(){c.Close()})
	must(t,writeAll(c,append([]byte{5,3,0},numericWire(u.LocalAddr())...)))
	h,e:=readFull(c,3);must(t,e)
	if !bytes.Equal(h,[]byte{5,0,0}){t.Fatal("association refused")}
	addr,e:=readAddress(c);must(t,e)
	if addr.host!="127.0.0.1" || addr.port==0 {t.Fatal("wrong relay")}
	must(t,c.SetDeadline(time.Time{}))
	return link{c,u,&net.UDPAddr{IP:local,Port:addr.port}}
}
func proxy(t testing.TB,d Dialer)*Proxy{
	p,e:=NewProxy(d,"t","p");must(t,e)
	t.Cleanup(p.Close)
	return p
}
func (l link) send(t testing.TB,port int) {
	_,e:=l.u.WriteToUDP(frame(port,16),l.relay);must(t,e)
}
func event(t *testing.T,ch <-chan string,want string){
	t.Helper()
	select{case got:=<-ch: if got!=want{t.Fatalf("got %s, expected %s",got,want)}
	case <-time.After(4*time.Second):t.Fatalf("no %s",want)}
}

type pipe struct{net.Conn; peer net.Conn; key string; sent chan string; closed chan struct{}; once sync.Once}
func (c *pipe) Write(b []byte)(int,error) {
	select{case c.sent<-c.key:return len(b),nil;case <-c.closed:return 0,net.ErrClosed}
}
func (c *pipe) Close()error{
	c.once.Do(func(){close(c.closed);c.peer.Close()})
	return c.Conn.Close()
}
func remote(key string,sent chan string)*pipe {
	a,b:=net.Pipe()
	return &pipe{Conn:a,peer:b,key:key,sent:sent,closed:make(chan struct{})}
}
const target="192.0.2.7:"
type stalled struct{*pipe; entered chan struct{}; release chan struct{}}
func (c *stalled) Write(b []byte)(int,error){
	close(c.entered)
	select{case <-c.release:return c.pipe.Write(b);case <-c.closed:return 0,net.ErrClosed}
}

func TestProofHOL(t *testing.T){
	for _,stage:=range []string{"dial","write"}{
		t.Run(stage,func(t *testing.T){
			entered,release:=make(chan struct{}),make(chan struct{})
			var once sync.Once
			unblock:=func(){once.Do(func(){close(release)})}
			sent,independent:=make(chan string,16),make(chan string,16)
			p:=proxy(t,dialFn(func(ctx context.Context,n,k string)(net.Conn,error){
				if k==target+"1003"{return remote(k,independent),nil}
				if k==target+"1002"{
					if stage=="write"{return &stalled{remote(k,sent),entered,release},nil}
					close(entered)
					select{case <-release:case <-ctx.Done():return nil,ctx.Err()}
				}
				return remote(k,sent),nil
			}))
			defer unblock()
			l,other:=associate(t,p),associate(t,p)
			l.send(t,1001);event(t,sent,target+"1001")
			l.send(t,1002)
			select{case <-entered:case <-time.After(2*time.Second):t.Fatal("no stall")}
			at:=time.Now()
			l.send(t,1001)
			other.send(t,1003);event(t,independent,target+"1003")
			free:=time.Since(at)
			select{case <-sent:t.Fatal("passed stalled writer");case <-time.After(250*time.Millisecond):}
			unblock()
			event(t,sent,target+"1002");event(t,sent,target+"1001")
			t.Logf("%s same=%s different=%s",stage,time.Since(at),free)
		})
	}
}

func TestProofCancelDial(t *testing.T){
	started:=make(chan struct{})
	p:=proxy(t,dialFn(func(ctx context.Context,n,k string)(net.Conn,error){
		close(started);<-ctx.Done();return nil,ctx.Err()
	}))
	l:=associate(t,p)
	l.send(t,1001)
	select{case <-started:case <-time.After(2*time.Second):t.Fatal("dial")}
	l.c.Close()
	ended:=make(chan struct{})
	go func(){p.Close();close(ended)}()
	select{case <-ended:case <-time.After(time.Second):t.Fatal("pending dial was not canceled")}
}

func TestProofAuthCap(t *testing.T){
	sent:=make(chan string,32)
	var n atomic.Int32
	p:=proxy(t,dialFn(func(ctx context.Context,network,k string)(net.Conn,error){
		n.Add(1);return remote(k,sent),nil
	}))
	c,ok:=dialControl(t,p,'x');c.Close();if ok{t.Fatal("wrong password accepted")}
	l:=associate(t,p)
	other,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:local});must(t,e);defer other.Close()
	_,e=other.WriteToUDP(frame(9001,16),l.relay);must(t,e)
	bad:=frame(9002,16);bad[2]=1
	_,e=l.u.WriteToUDP(bad,l.relay);must(t,e)
	for i:=0;i<16;i++ {l.send(t,1001+i);event(t,sent,target+strconv.Itoa(1001+i))}
	l.send(t,1017);l.send(t,1001);event(t,sent,target+"1001")
	if n.Load()!=16 || maxAssocFlows!=16 || maxConnections!=32 {t.Fatal("cap or admission changed",n.Load())}
}

func memory(t testing.TB)(*netstack.Net,*gonet.UDPConn){
	t.Helper()
	tun,s,e:=netstack.CreateNetTUN([]netip.Addr{host},nil,1420);must(t,e)
	t.Cleanup(func(){tun.Close()})
	server,e:=s.ListenUDPAddrPort(netip.AddrPortFrom(host,9000));must(t,e)
	t.Cleanup(func(){server.Close()})
	return s,server
}
func TestProofSocket(t *testing.T){
	s,server:=memory(t)
	c,e:=s.DialUDPAddrPort(netip.AddrPort{},netip.AddrPortFrom(host,9000));must(t,e)
	defer c.Close()
	must(t,c.SetWriteDeadline(time.Now().Add(-1)))
	_,e=c.Write([]byte("d"))
	var ne net.Error
	if !errors.As(e,&ne)||!ne.Timeout(){t.Fatal("write timeout",e)}
	must(t,c.SetWriteDeadline(time.Time{}))
	_,e=c.Write([]byte("d"));must(t,e)
	must(t,server.SetReadDeadline(time.Now().Add(time.Second)))
	var b [4]byte
	n,e:=server.Read(b[:]);must(t,e)
	if n!=1||b[0]!='d'{t.Fatal("payload")}
	done:=make(chan error,1)
	read:=func(){var x [8]byte;_,e:=c.Read(x[:]);done<-e}
	must(t,c.SetReadDeadline(time.Now().Add(time.Minute)))
	go read()
	time.Sleep(5*time.Millisecond)
	must(t,c.SetReadDeadline(time.Now().Add(10*time.Millisecond)))
	select{case e:=<-done: if !errors.As(e,&ne)||!ne.Timeout(){t.Fatal("read timeout",e)}
	case <-time.After(2*time.Second): t.Fatal("deadline did not wake reader")}
	must(t,c.SetDeadline(time.Now().Add(100*time.Millisecond)))
	go read()
	time.Sleep(5*time.Millisecond)
	must(t,c.Close())
	select{case e:=<-done:if e==nil||errors.As(e,&ne)&&ne.Timeout(){t.Fatal("close did not interrupt",e)}
	case <-time.After(time.Second):t.Fatal("blocked after close")}
	time.Sleep(110*time.Millisecond)
}

func TestProofSendOnly(t *testing.T){
	// Real 35 s timeout and real connected gonet socket. Read every request
	// at the destination but deliberately send no datagrams back.
	if udpIdleTimeout!=35*time.Second || connectTimeout!=8*time.Second {t.Fatal("timeout changed")}
	s,server:=memory(t)
	var calls atomic.Int32
	p:=proxy(t,dialFn(func(ctx context.Context,n,k string)(net.Conn,error){
		calls.Add(1);return s.DialContext(ctx,n,k)
	}))
	l:=associate(t,p)
	at:=time.Now()
	must(t,server.SetReadDeadline(at.Add(43*time.Second)))
	var first string
	for i:=0;i<=37;i++{
		time.Sleep(time.Until(at.Add(time.Duration(i)*time.Second)))
		l.send(t,9000)
		var b [32]byte
		n,from,e:=server.ReadFrom(b[:]);must(t,e)
		if n!=16{t.Fatal("truncated")}
		if first==""{first=from.String()}
		if calls.Load()==2 {
			t.Logf("send-only redial t=%v packets=%d source_changed=%t",time.Since(at),i+1,first!=from.String())
			return
		}
	}
	t.Fatal("expected second dial on 36.0.7 proxy")
}

func resources() (int,int) {
	fd,_:=os.ReadDir("/proc/self/fd")
	return len(fd),runtime.NumGoroutine()
}
func TestProofLifecycle(t *testing.T){
	sent:=make(chan string,1)
	cycle:=func(){
		p,e:=NewProxy(dialFn(func(ctx context.Context,n,k string)(net.Conn,error){return remote(k,sent),nil}),"t","p")
		must(t,e)
		l:=associate(t,p);l.send(t,9000);event(t,sent,target+"9000")
		l.c.Close();l.u.Close();p.Close()
	}
	for i:=0;i<8;i++{cycle()}
	runtime.GC();time.Sleep(50*time.Millisecond)
	fd0,g0:=resources()
	for i:=0;i<96;i++{cycle()}
	runtime.GC();time.Sleep(100*time.Millisecond)
	fd,g:=resources()
	t.Logf("cycles=96 fds=%d->%d goroutines=%d->%d",fd0,fd,g0,g)
	if fd>fd0||g>g0+1{t.Fatal("residual resources")}
}

func cpuNS() int64 {
	var u syscall.Rusage
	if e:=syscall.Getrusage(syscall.RUSAGE_SELF,&u);e!=nil{panic(e)}
	return u.Utime.Nano()+u.Stime.Nano()
}
func measure(b *testing.B, f func(int)){
	b.ReportAllocs()
	b.ResetTimer()
	a:=cpuNS()
	for i:=0;i<b.N;i++{ f(i) }
	cost:=cpuNS()-a
	b.StopTimer()
	b.ReportMetric(float64(cost)/float64(b.N),"cpu-ns/op")
}
func BenchmarkDeadline(b *testing.B){
	for _,name:=range []string{"Write8s","Read35s","Pair"}{
		b.Run(name,func(b *testing.B){
			c:=gonet.NewUDPConn(nil,nil,nil)
			defer c.SetDeadline(time.Time{})
			measure(b,func(i int){
				if name!="Read35s" {c.SetWriteDeadline(time.Now().Add(connectTimeout))}
				if name!="Write8s" {c.SetReadDeadline(time.Now().Add(udpIdleTimeout))}
			})
		})
	}
}

func BenchmarkUDP(b *testing.B){
	for _,sz:=range []int{1200}{
		b.Run(fmt.Sprint(sz),func(b *testing.B){
			s,server:=memory(b)
			p:=proxy(b,s)
			l:=associate(b,p)
			must(b,server.SetDeadline(time.Now().Add(45*time.Second)))
			must(b,l.u.SetDeadline(time.Now().Add(45*time.Second)))
			done:=make(chan error,1)
			go func(){
				var buf [1600]byte
				for {
					n,from,e:=server.ReadFrom(buf[:])
					if e!=nil {done<-e;return}
					if _,e=server.WriteTo(buf[:n],from);e!=nil{done<-e;return}
				}
			}()
			defer func(){server.Close();<-done}()
			msg:=frame(9000,sz)
			var result [1600]byte
			exchange:=func(i int){
				binary.BigEndian.PutUint64(msg[10:],uint64(i))
				if _,e:=l.u.WriteToUDP(msg,l.relay);e!=nil{b.Fatal(e)}
				n,_,e:=l.u.ReadFromUDPAddrPort(result[:])
				if e!=nil||!bytes.Equal(result[:n],msg){b.Fatal("bad UDP reply",n,e)}
			}
			for i:=0;i<128;i++{exchange(i)}
			b.SetBytes(int64(sz))
			measure(b,exchange)
		})
	}
}
