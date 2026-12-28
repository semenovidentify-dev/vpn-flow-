// SPDX-License-Identifier: Apache-2.0
package awglab

import (
    "bytes"
    "context"
    "encoding/binary"
    "errors"
    "io"
    "net"
    "net/netip"
    "fmt"
    "runtime"
    "syscall"
    "testing"
    "time"

    "github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
)

// TCP creates one worker per P at construction. The pinned arm64 + race
// sleep primitive spins (see standalone probe), so create just one TCP
// worker per fixture and immediately restore parallelism for all I/O.
// This is a test-only resource bound. Timed runs already have just one P.
func oneWorker() func() {
    old:=runtime.GOMAXPROCS(1)
    return func(){runtime.GOMAXPROCS(old)}
}

// Model only the plaintext AWG netstack boundary. No peer, real interface,
// external traffic or key. Use a distinct synthetic destination so HandleLocal
// cannot short-circuit the adapter. The peer reflects its own test packets.
func mirror(t testing.TB, p []byte, v6 bool, payload []byte) {
    off,width,iplen := 12,4,20
    if v6 {
        off,width,iplen = 8,16,40
        if p[0]>>4!=6 || p[6]!=17 { t.Fatal("expected IPv6 UDP") }
    } else if p[0]!=0x45 || p[9]!=17 { t.Fatal("expected IPv4 UDP") }
    if len(p)!=iplen+8+len(payload) || !bytes.Equal(p[iplen+8:],payload) {
        t.Fatal("TUN altered payload")
    }
    // Both checksums are invariant under these word permutations.
    for i:=off;i<off+width;i++ {p[i],p[i+width]=p[i+width],p[i]}
    for i:=iplen;i<iplen+2;i++ {p[i],p[i+2]=p[i+2],p[i]}
}

func boundary(t testing.TB, v6 bool, size int) func(int) {
    t.Helper()
    own:=netip.MustParseAddr("192.0.2.6")
    msg:=frame(9000,size)
    if v6 {
        own=netip.MustParseAddr("2001:db8::6")
        dst:=netip.MustParseAddr("2001:db8::7").As16()
        msg=append([]byte{0,0,0,4},dst[:]...)
        msg=binary.BigEndian.AppendUint16(msg,9000)
        msg=append(msg,frame(9000,size)[10:]...)
    }
    body:=msg[len(msg)-size:]
    restore:=oneWorker()
    dev,s,err:=netstack.CreateNetTUN([]netip.Addr{own},nil,1420)
    restore()
    must(t,err)
    t.Cleanup(func(){dev.Close()})
    l:=associate(t,proxy(t,s))
    must(t,l.u.SetDeadline(time.Now().Add(25*time.Second)))
    batch:=[][]byte{make([]byte,2048)}
    sizes:=make([]int,1)
    reply:=make([]byte,2048)
    const offset=16
    return func(i int){
        binary.BigEndian.PutUint64(body,uint64(i))
        _,err:=l.u.WriteToUDP(msg,l.relay)
        if err!=nil{t.Fatal(err)}
        batch[0]=batch[0][:2048]
        n,err:=dev.Read(batch,sizes,offset)
        if err!=nil{t.Fatal(err)}
        if n!=1 { t.Fatal("missing packet") }
        batch[0]=batch[0][:offset+sizes[0]]
        mirror(t,batch[0][offset:],v6,body)
        n,err=dev.Write(batch,offset)
        if err!=nil{t.Fatal(err)}
        if n!=1 {t.Fatal("missing injected packet")}
        n,_,err=l.u.ReadFromUDPAddrPort(reply)
        if err!=nil || !bytes.Equal(reply[:n],msg){t.Fatal("bad proxy frame",n,err)}
    }
}

func TestAdapterRoundTrips(t *testing.T) {
    for _,v6:=range []bool{false,true} {
        for _,size:=range []int{8,511,1200,1372}{
            t.Run(fmt.Sprintf("v6=%t/size=%d",v6,size),func(t *testing.T){
                run:=boundary(t,v6,size)
                for i:=0;i<80;i++{run(i)}
            })
        }
    }
}

// Queue 16 different replies before the client reads any of them. Reuse
// caller storage immediately. Old datagrams must retain their exact bytes.
func TestAdapterQueued(t *testing.T) {
    restore:=oneWorker()
    dev,s,e:=netstack.CreateNetTUN([]netip.Addr{netip.MustParseAddr("192.0.2.6")},nil,1420)
    restore()
    must(t,e)
    defer dev.Close()
    c,e:=s.DialUDPAddrPort(netip.AddrPort{},netip.AddrPortFrom(host,9000))
    must(t,e)
    defer c.Close()
    must(t,c.SetDeadline(time.Now().Add(6*time.Second)))
    if _,e=dev.Write([][]byte{{0x70}},0);!errors.Is(e,syscall.EAFNOSUPPORT){t.Fatal("bad family accepted")}
    pkt:=[][]byte{make([]byte,2048)}
    lens:=[]int{0}
    finished:=make(chan error,1)
    for i:=0;i<16;i++ {
        msg:=bytes.Repeat([]byte{byte(i+1)},1200)
        go func(){_,e:=c.Write(msg);finished<-e}()
        pkt[0]=pkt[0][:2048]
        _,e=dev.Read(pkt,lens,0)
        must(t,e)
        must(t,<-finished)
        pkt[0]=pkt[0][:lens[0]]
        mirror(t,pkt[0],false,msg)
        _,e=dev.Write(pkt,0)
        must(t,e)
        clear(pkt[0])
    }
    var buf [1400]byte
    for i:=0;i<16;i++{
        n,err:=c.Read(buf[:])
        must(t,err)
        if !bytes.Equal(buf[:n],bytes.Repeat([]byte{byte(i+1)},1200)){ t.Fatal("alias or reorder",i) }
    }
}

// TCP embeds the same deadlineTimer. This smoke check uses an in-memory
// local connection and tests the timer, not TCP over the TUN boundary.
func TestAdapterSharedTCP(t *testing.T) {
    restore:=oneWorker()
    s,_:=memory(t)
    restore()
    addr:=netip.AddrPortFrom(host,9002)
    listener,e:=s.ListenTCPAddrPort(addr)
    must(t,e)
    defer listener.Close()
    ctx,cancel:=context.WithTimeout(context.Background(),4*time.Second)
    defer cancel()
    c,e:=s.DialContextTCPAddrPort(ctx,addr)
    must(t,e)
    defer c.Close()
    d,e:=listener.Accept()
    must(t,e)
    defer d.Close()
    must(t,d.SetDeadline(time.Now().Add(4*time.Second)))
    for i:=0;i<25;i++ {must(t,c.SetDeadline(time.Now().Add(time.Second)))}
    must(t,c.SetReadDeadline(time.Now().Add(10*time.Millisecond)))
    var b [3]byte
    _,e=c.Read(b[:])
    var ne net.Error
    if !errors.As(e,&ne)||!ne.Timeout(){t.Fatal("expected read timeout",e)}
    must(t,c.SetReadDeadline(time.Time{}))
    must(t,writeAll(c,[]byte("tcp")))
    _,e=io.ReadFull(d,b[:])
    must(t,e)
    must(t,writeAll(d,b[:]))
    must(t,c.SetReadDeadline(time.Now().Add(time.Second)))
    _,e=io.ReadFull(c,b[:])
    must(t,e)
    if string(b[:])!="tcp"{t.Fatal("incorrect TCP data")}
}

func BenchmarkBoundary(b *testing.B){
    run:=boundary(b,false,1200)
    for i:=0;i<128;i++ {run(i)}
    b.SetBytes(1200)
    measure(b,run)
}
