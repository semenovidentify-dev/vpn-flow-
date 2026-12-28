// SPDX-License-Identifier: Apache-2.0
package awglab

import (
	"bytes"
	"context"
	"encoding/binary"
	"net"
	"runtime"
	"sync/atomic"
	"testing"
	"time"
)

// Deliberately unavailable pipe reader. net.Pipe implements the actual
// 8-second write deadline and closes, unlike a stub that ignores them.
type slowWriter struct {
	net.Conn
	entered chan struct{}
}

func (w *slowWriter) Write(b []byte) (int, error) {
	close(w.entered)
	return w.Conn.Write(b)
}

func TestStopDuringWrite(t *testing.T) {
	a,b := net.Pipe()
	defer b.Close()
	w := &slowWriter{a, make(chan struct{})}
	p := proxy(t, dialFn(func(context.Context, string, string)(net.Conn,error) {
		return w,nil
	}))
	l := associate(t,p)
	l.send(t,9000)
	select {
	case <-w.entered:
	case <-time.After(2*time.Second): t.Fatal("write not entered")
	}
	at := time.Now()
	p.Close()
	d := time.Since(at)
	t.Logf("Proxy.Close with blocked deadline-aware net.Pipe write: %v",d)
	if d < 7*time.Second || d > 11*time.Second { t.Fatal("unexpected baseline timing") }
}

func TestQuietAssociation(t *testing.T) {
	s,server:=memory(t)
	var calls atomic.Int32
	p:=proxy(t,dialFn(func(ctx context.Context,n,k string)(net.Conn,error) {
		calls.Add(1)
		return s.DialContext(ctx,n,k)
	}))
	l:=associate(t,p)
	must(t,l.u.SetDeadline(time.Now().Add(4*time.Second)))
	must(t,server.SetDeadline(time.Now().Add(4*time.Second)))
	l.send(t,9000)
	var buf [128]byte
	n,from,err:=server.ReadFrom(buf[:])
	must(t,err)
	_,err=server.WriteTo(buf[:n],from)
	must(t,err)
	n,_,err=l.u.ReadFromUDPAddrPort(buf[:])
	must(t,err)
	if !bytes.Equal(buf[:n],frame(9000,16)){t.Fatal("mismatched reply")}
	must(t,l.u.SetDeadline(time.Time{}))
	must(t,server.SetDeadline(time.Time{}))
	time.Sleep(150*time.Millisecond)
	for i:=1;i<=4;i++ {
		f0,g0:=resources()
		var m0,m1 runtime.MemStats
		runtime.ReadMemStats(&m0)
		t0,c0:=time.Now(),cpuNS()
		time.Sleep(10*time.Second)
		cost:=cpuNS()-c0
		wall:=time.Since(t0)
		runtime.ReadMemStats(&m1)
		f,g:=resources()
		t.Logf("idle %d wall_ns=%d cpu_ns=%d cpu_pct=%.5f total_alloc_delta=%d heap=%d fds=%d->%d go=%d->%d dials=%d down=%d",
			i,wall.Nanoseconds(),cost,100*float64(cost)/float64(wall),m1.TotalAlloc-m0.TotalAlloc,m1.HeapAlloc,f0,f,g0,g,calls.Load(),p.ReceivedBytes())
		if p.ReceivedBytes()!=16 || calls.Load()!=1 || f>f0 { t.Fatal("unexpected activity") }
	}
	// The association remains authorized, the 35 s silent flow must expire.
	must(t,server.SetReadDeadline(time.Now().Add(2*time.Second)))
	l.send(t,9000)
	_,_,err=server.ReadFrom(buf[:])
	must(t,err)
	if calls.Load()!=2{ t.Fatal("idle flow was not released") }
}

// Cost control: same payload, deadline cadence, memory NIC and echo server.
// No SOCKS relay or OS UDP sockets. Not a proposed routing implementation.
func BenchmarkStackOnly(b *testing.B) {
	s,server:=memory(b)
	c,e:=s.DialContext(context.Background(),"udp",target+"9000")
	must(b,e)
	defer c.Close()
	must(b,server.SetDeadline(time.Now().Add(45*time.Second)))
	done:=make(chan struct{})
	go func(){
		defer close(done)
		var buf [1600]byte
		for {
			n,from,e:=server.ReadFrom(buf[:])
			if e!=nil{return}
			if _,e=server.WriteTo(buf[:n],from);e!=nil{return}
		}
	}()
	defer func(){server.Close();<-done}()
	msg:=frame(9000,1200)[10:]
	var buf [1600]byte
	exchange:=func(i int){
		binary.BigEndian.PutUint64(msg,uint64(i))
		c.SetWriteDeadline(time.Now().Add(connectTimeout))
		if n,e:=c.Write(msg);n!=len(msg)||e!=nil{b.Fatal(e)}
		c.SetReadDeadline(time.Now().Add(udpIdleTimeout))
		n,e:=c.Read(buf[:])
		if e!=nil||!bytes.Equal(buf[:n],msg){b.Fatal("bad echo",n,e)}
	}
	for i:=0;i<128;i++ {exchange(i)}
	b.SetBytes(1200)
	measure(b,exchange)
}

// Independent lower-level control: just the 1210-byte loopback roundtrip.
// Like the relay, this server sees a sender and responds with WriteToUDP.
func BenchmarkOSLoop(b *testing.B) {
	a,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:local});must(b,e);defer a.Close()
	z,e:=net.ListenUDP("udp4",&net.UDPAddr{IP:local});must(b,e)
	addr:=z.LocalAddr().(*net.UDPAddr)
	client:=a.LocalAddr().(*net.UDPAddr)
	must(b,a.SetDeadline(time.Now().Add(45*time.Second)))
	must(b,z.SetDeadline(time.Now().Add(45*time.Second)))
	done:=make(chan struct{})
	go func(){
		defer close(done)
		var buf [1600]byte
		for {
			n,from,e:=z.ReadFromUDPAddrPort(buf[:])
			if e!=nil{return}
			if !udpSenderMatches(from,client.AddrPort()){continue}
			if _,e=z.WriteToUDP(buf[:n],client);e!=nil{return}
		}
	}()
	defer func(){z.Close();<-done}()
	msg:=frame(9000,1200)
	var result [1600]byte
	exchange:=func(i int){
		binary.BigEndian.PutUint64(msg[10:],uint64(i))
		if _,e:=a.WriteToUDP(msg,addr);e!=nil{b.Fatal(e)}
		n,_,e:=a.ReadFromUDPAddrPort(result[:])
		if e!=nil||!bytes.Equal(result[:n],msg){b.Fatal("bad UDP reply",n,e)}
	}
	for i:=0;i<128;i++{exchange(i)}
	b.SetBytes(1200)
	measure(b,exchange)
}
