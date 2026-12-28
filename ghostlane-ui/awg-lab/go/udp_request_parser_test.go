package awglab

import (
 "bytes"
 "encoding/binary"
 "fmt"
 "net"
 "net/netip"
 "strconv"
 "testing"
)

func legacyUDPDestination(frame []byte)(string,[]byte,[]byte,bool){
 if len(frame)<4||frame[0]!=0||frame[1]!=0||frame[2]!=0{return "",nil,nil,false}
 r:=bytes.NewReader(frame[3:])
 d,e:=readAddress(r);if e!=nil||d.port==0{return "",nil,nil,false}
 return d.String(),d.wire,frame[len(frame)-r.Len():],true
}
func fixtureUDPFrame(wire,payload []byte)[]byte{
 f:=append([]byte{0,0,0},wire...)
 return append(f,payload...)
}
func fixtureDomainWire(host string,port uint16)[]byte{
 wire:=append([]byte{3,byte(len(host))},[]byte(host)...)
 return binary.BigEndian.AppendUint16(wire,port)
}
func fixtureIPWire(ip string,port uint16,mapped bool)[]byte{
 addr:=netip.MustParseAddr(ip)
 if addr.Is4()&&!mapped{a:=addr.As4();return binary.BigEndian.AppendUint16(append([]byte{1},a[:]...),port)}
 a:=addr.As16();return binary.BigEndian.AppendUint16(append([]byte{4},a[:]...),port)
}
func TestUDPDatagramParseLegacyParity(t *testing.T){
 maxDomain:=string(bytes.Repeat([]byte{0x61},255))
 wires:=[][]byte{
  fixtureIPWire("192.0.2.10",443,false),
  fixtureIPWire("2001:db8::1",65535,false),
  fixtureIPWire("::ffff:192.0.2.10",443,true),
  fixtureDomainWire("Example.TEST",53),
  fixtureDomainWire("192.0.2.10",443),
  fixtureDomainWire("2001:db8::1",443),
  fixtureDomainWire("d\x00\xff",123), // preserve existing raw-byte parsing
  fixtureDomainWire(maxDomain,443),
 }
 check:=func(f []byte){
  t.Helper()
  oldKey,oldWire,oldPayload,oldOK:=legacyUDPDestination(f)
  got,ok:=parseUDPDestination(f)
  if ok!=oldOK{t.Fatalf("admission mismatch len=%d got=%t want=%t",len(f),ok,oldOK)}
  if ok{
   key:=net.JoinHostPort(got.host(),strconv.Itoa(int(got.port)))
   if key!=oldKey||!bytes.Equal(got.wire,oldWire)||!bytes.Equal(got.payload,oldPayload){t.Fatalf("destination or payload mismatch %q %q",key,oldKey)}
  }
 }
 for _,wire:=range wires{
  for _,n:=range []int{0,1,64,1200,1472,65535-3-len(wire)}{
   f:=fixtureUDPFrame(wire,bytes.Repeat([]byte{0xa7},n));check(f)
  }
  f:=fixtureUDPFrame(wire,[]byte{1,2,3})
  for n:=0;n<3+len(wire);n++{check(f[:n])}
  for _,i:=range []int{0,1,2}{ bad:=append([]byte(nil),f...);bad[i]=1;check(bad)}
  noPort:=append([]byte(nil),f...);noPort[3+len(wire)-2]=0;noPort[3+len(wire)-1]=0;check(noPort)
 }
 check([]byte{0,0,0,9,1,2,3})
 check([]byte{0,0,0,3,0,1,2})
}
func TestUDPSenderAuthorizationParity(t *testing.T){
 expected:=netip.MustParseAddrPort("127.0.0.1:12345")
 for _,s:=range []string{"127.0.0.1:12345","[::ffff:127.0.0.1]:12345","127.0.0.1:12346","127.0.0.2:12345","[::1]:12345"}{
  a:=netip.MustParseAddrPort(s)
  want:=net.IP(a.Addr().AsSlice()).Equal(net.IP(expected.Addr().AsSlice()))&&a.Port()==expected.Port()
  if got:=udpSenderMatches(a,expected);got!=want{t.Fatalf("sender admission mismatch %s",s)}
 }
}
func TestUDPFlowCacheLegacyAliasAndCapacity(t *testing.T){
 cache:=newUDPFlowCache()
 parse:=func(w []byte)udpDestination{d,ok:=parseUDPDestination(fixtureUDPFrame(w,nil));if !ok{t.Fatal("fixture parse")};return d}
 v4:=parse(fixtureIPWire("192.0.2.10",443,false))
 mapped:=parse(fixtureIPWire("::ffff:192.0.2.10",443,true))
 domainLiteral:=parse(fixtureDomainWire("192.0.2.10",443))
 literalFirst:=cache.insert(domainLiteral,domainLiteral.host(),nil)
 if cache.lookup(v4)!=literalFirst||cache.lookup(mapped)!=literalFirst||cache.size!=1{t.Fatal("old host identity/IPv4-mapped alias lost")}
 cache.remove(literalFirst)
 if cache.lookup(v4)!=nil||cache.lookup(domainLiteral)!=nil||cache.size!=0{t.Fatal("stale alias after removal")}
 numericFirst:=cache.insert(v4,v4.host(),nil)
 if cache.lookup(mapped)!=numericFirst||cache.lookup(domainLiteral)!=numericFirst{t.Fatal("numeric first legacy alias lost")}
 cache.remove(literalFirst) // stale receiver must not remove new flow
 if cache.lookup(v4)!=numericFirst||cache.size!=1{t.Fatal("stale cleanup removed replacement")}
 cache.remove(numericFirst)
 v6:=parse(fixtureIPWire("2001:db8::1",443,false))
 v6Literal:=parse(fixtureDomainWire("2001:db8::1",443))
 nonCanonicalV6:=parse(fixtureDomainWire("2001:0db8:0:0:0:0:0:1",443))
 f6:=cache.insert(v6,v6.host(),nil)
 if cache.lookup(v6Literal)!=f6||cache.lookup(nonCanonicalV6)!=nil{t.Fatal("legacy IPv6 literal matching changed")}
 cache.remove(f6)
 for i:=0;i<maxAssocFlows;i++{
  d:=parse(fixtureDomainWire(fmt.Sprintf("domain-%d.test",i),uint16(53+i)))
  cache.insert(d,d.host(),nil)
  if cache.lookup(d)==nil{t.Fatal("owned domain lookup lost")}
 }
 if cache.size!=maxAssocFlows{t.Fatal("actual flow count incorrect")}
 // Different port/case remain distinct (old JoinHostPort behavior).
 if cache.lookup(parse(fixtureDomainWire("DOMAIN-0.test",53)))!=nil||
  cache.lookup(parse(fixtureDomainWire("domain-0.test",54)))!=nil{t.Fatal("domain case/port normalized unexpectedly")}
}
var udpFlowSink *packetFlow
var udpPayloadLenSink int
func TestUDPDomainOwnedOnMiss(t *testing.T){
 wire:=fixtureDomainWire("stable.test",443)
 original:=fixtureUDPFrame(wire,[]byte{1,2})
 d,ok:=parseUDPDestination(original);if !ok{t.Fatal("fixture")}
 cache:=newUDPFlowCache();f:=cache.insert(d,d.host(),nil)
 for i:=range original{original[i]=0}
 fresh,ok:=parseUDPDestination(fixtureUDPFrame(wire,nil));if !ok{t.Fatal("fixture")}
 if cache.lookup(fresh)!=f||f.host!="stable.test"{t.Fatal("flow retained borrowed domain bytes")}
}
func TestExistingUDPFlowNoAllocations(t *testing.T){
 for _,wire:=range [][]byte{
  fixtureIPWire("192.0.2.10",443,false),
  fixtureIPWire("2001:db8::1",443,false),
  fixtureIPWire("::ffff:192.0.2.10",443,true),
  fixtureDomainWire(string(bytes.Repeat([]byte{'x'},255)),443),
 }{
  frame:=fixtureUDPFrame(wire,bytes.Repeat([]byte{1},1472))
  cache:=newUDPFlowCache()
  dst,ok:=parseUDPDestination(frame);if !ok{t.Fatal("fixture")}
  f:=cache.insert(dst,dst.host(),nil)
  allocs:=testing.AllocsPerRun(1000,func(){
   d,ok:=parseUDPDestination(frame);if !ok{panic("parser")}
   udpFlowSink=cache.lookup(d);udpPayloadLenSink=len(d.payload)
  })
  if allocs!=0||udpFlowSink!=f||udpPayloadLenSink!=1472{t.Fatalf("existing flow allocations or mismatch: %f",allocs)}
 }
}
func BenchmarkUDPDatagramExistingFlow(b *testing.B){
 cases:=[]struct{name string;wire []byte}{
  {"ipv4",fixtureIPWire("192.0.2.10",443,false)},
  {"ipv6",fixtureIPWire("2001:db8::1",443,false)},
  {"mapped",fixtureIPWire("::ffff:192.0.2.10",443,true)},
  {"domain",fixtureDomainWire("example.test",443)},
  {"max-domain",fixtureDomainWire(string(bytes.Repeat([]byte{'x'},255)),443)},
 }
 for _,c:=range cases{for _,n:=range []int{64,1200,1472}{
  frame:=fixtureUDPFrame(c.wire,bytes.Repeat([]byte{0x5c},n))
  key,_,_,ok:=legacyUDPDestination(frame);if !ok{b.Fatal("fixture")}
  old:=map[string]*packetFlow{key:&packetFlow{}}
  dst,ok:=parseUDPDestination(frame);if !ok{b.Fatal("fixture")}
  cache:=newUDPFlowCache();cache.insert(dst,dst.host(),nil)
  b.Run(fmt.Sprintf("%s/%d/legacy",c.name,n),func(b *testing.B){
   b.ReportAllocs();b.SetBytes(int64(n));b.ResetTimer()
   for i:=0;i<b.N;i++{key,_,payload,ok:=legacyUDPDestination(frame);if !ok{panic("old")};udpFlowSink=old[key];udpPayloadLenSink=len(payload)}
  })
  b.Run(fmt.Sprintf("%s/%d/reused",c.name,n),func(b *testing.B){
   b.ReportAllocs();b.SetBytes(int64(n));b.ResetTimer()
   for i:=0;i<b.N;i++{d,ok:=parseUDPDestination(frame);if !ok{panic("new")};udpFlowSink=cache.lookup(d);udpPayloadLenSink=len(d.payload)}
  })
 }}
}
