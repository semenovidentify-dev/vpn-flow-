package awglab

import (
 "bytes"
 "fmt"
 "sync"
 "testing"
)

// Verify exact SOCKS5 RSV/FRAG/address bytes and datagram boundaries,
// including short replies after long ones and oversized replies. The flow
// owns the frame and only writes synchronously; another flow has a new frame.
func TestUDPResponseFrame(t *testing.T) {
 wires:=[][]byte{
  {1,127,0,0,1,0x01,0xbb}, // IPv4
  {4,0x20,1,0xdb,8,0,0,0,0,0,0,0,0,0,0,0,1,0x01,0xbb}, // IPv6
  {3,3,'a','b','c',0x01,0xbb}, // fallback domain wire
 }
 for _,wire:=range wires {
  t.Run(fmt.Sprintf("type-%d",wire[0]),func(t *testing.T){
   frame:=newUDPResponseFrame(wire)
   header:=3+len(wire)
   if len(frame.payload())!=65535 {t.Fatal("read width changed")}
   max:=65507-header
   for _,n:=range []int{1200,1,0,127,max,64,max+1,65535,-1,65536}{
    if n>=0&&n<=65535 {
     for i:=range frame.payload()[:n] {frame.payload()[i]=byte((i+n)%251)}
    }
    got:=frame.datagram(n)
    if n<0||n>max {if got!=nil{t.Fatalf("oversized or invalid response admitted: %d",n)};continue}
    want:=make([]byte,header+n)
    copy(want[3:],wire)
    for i:=0;i<n;i++{want[header+i]=byte((i+n)%251)}
    if !bytes.Equal(got,want){t.Fatalf("SOCKS datagram mismatch for length=%d",n)}
   }
   if !bytes.Equal(frame.packet[:3],[]byte{0,0,0})||!bytes.Equal(frame.packet[3:header],wire){t.Fatal("header changed")}
  })
 }
}

func TestIndependentUDPResponseFrames(t *testing.T) {
 var wg sync.WaitGroup
 // Deliberately different endpoints and payload bytes. Run under go test -race.
 for id:=0;id<8;id++ {
  id:=id
  wg.Add(1)
  go func(){
   defer wg.Done()
   wire:=[]byte{1,127,0,0,byte(id+1),0x01,0xbb}
   f:=newUDPResponseFrame(wire)
   for i:=0;i<128;i++{
    n:=(i*17)%1372
    for j:=range f.payload()[:n]{f.payload()[j]=byte(id+1)}
    packet:=f.datagram(n)
    if len(packet)!=3+len(wire)+n||!bytes.Equal(packet[3:3+len(wire)],wire){t.Error("frame length/header mixed across flows");return}
    for _,v:=range packet[3+len(wire):]{if v!=byte(id+1){t.Error("payload mixed across flows");return}}
   }
  }()
 }
 wg.Wait()
}

var udpFrameBenchmarkSink []byte
func BenchmarkUDPResponseFraming(b *testing.B){
 wire:=[]byte{1,127,0,0,1,0x01,0xbb}
 for _,n:=range []int{64,512,1200,4096}{
  payload:=bytes.Repeat([]byte{0x42},n)
  b.Run(fmt.Sprintf("legacy/%d",n),func(b *testing.B){
   response:=make([]byte,65535)
   b.ReportAllocs();b.SetBytes(int64(n));b.ResetTimer()
   for i:=0;i<b.N;i++{
    // Match old code: read into response first, then allocate/copy full frame.
    copy(response,payload)
    packet:=make([]byte,3+len(wire)+n)
    copy(packet[3:],wire);copy(packet[3+len(wire):],response[:n])
    udpFrameBenchmarkSink=packet
   }
  })
  b.Run(fmt.Sprintf("reused/%d",n),func(b *testing.B){
   frame:=newUDPResponseFrame(wire)
   b.ReportAllocs();b.SetBytes(int64(n));b.ResetTimer()
   for i:=0;i<b.N;i++{
    // Match new code: read payload directly into the header-prefixed frame.
    copy(frame.payload(),payload)
    udpFrameBenchmarkSink=frame.datagram(n)
   }
  })
 }
}
