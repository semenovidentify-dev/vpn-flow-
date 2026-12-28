package org.olcbox.app.awglab
import java.net.InetAddress
import java.util.Base64
fun main(){
 val key=Base64.getEncoder().encodeToString(ByteArray(32){(it+1).toByte()})
 val pub=Base64.getEncoder().encodeToString(ByteArray(32){(it+97).toByte()})
 val raw="""[Interface]
 PrivateKey = $key
 Address = 10.77.0.2/32
 DNS = 10.77.0.1
 Jc = 2
 Jmin = 32
 Jmax = 64
 S1 = 7
 S2 = 11
 H1 = 101
 H2 = 102
 H3 = 103
 H4 = 104

 [Peer]
 PublicKey = $pub
 AllowedIPs = 0.0.0.0/0
 Endpoint = synthetic.example:51820
 PersistentKeepalive = 25
 """.trimIndent().toByteArray()
 OfficialAwgProfileLab.validate(raw)
 var calls=0
 val p=OfficialAwgProfileLab.prepare(raw){
  check(it=="synthetic.example");calls++
  InetAddress.getByAddress(byteArrayOf(127,0,0,1))
 }
 check(calls==1&&p.addresses=="10.77.0.2"&&p.dns=="10.77.0.1")
 check(p.uapi.contains("endpoint=127.0.0.1:51820"))
 check(p.uapi.contains("jc=2"))
 check(!p.toString().contains(key))
 check(runCatching{OfficialAwgProfileLab.validate(raw.toString(Charsets.UTF_8).replace("AllowedIPs = 0.0.0.0/0","AllowedIPs = 10.0.0.0/8").toByteArray())}.isFailure)
 check(runCatching{OfficialAwgProfileLab.validate(raw.toString(Charsets.UTF_8).replace("Jc = 2","Invented = bad").toByteArray())}.isFailure)
 check(runCatching{OfficialAwgProfileLab.validate(ByteArray(OfficialAwgProfileLab.MAX_BYTES+1))}.isFailure)
 check(runCatching{OfficialAwgProfileLab.validate(byteArrayOf(0xc3.toByte(),0x28))}.isFailure)
 check(runCatching{OfficialAwgProfileLab.prepare(raw){error("No resolver")}}.isFailure)
 check(p.directCompatible&&!p.directIPv6)
 fun prepare(source:String)=OfficialAwgProfileLab.prepare(source.toByteArray()){InetAddress.getByAddress(byteArrayOf(127,0,0,1))}
 val text=raw.toString(Charsets.UTF_8)
 val allowed6=text.replace("AllowedIPs = 0.0.0.0/0","AllowedIPs = 0.0.0.0/0, ::/0")
 val only4=prepare(allowed6)
 check(only4.directCompatible&&!only4.directIPv6)
 val addr6=allowed6.replace("Address = 10.77.0.2/32","Address = 10.77.0.2/32, fd77::2/128")
 val dual=prepare(addr6.replace("DNS = 10.77.0.1","DNS = 10.77.0.1, fd77::1"))
 check(dual.directCompatible&&dual.directIPv6&&dual.directAddresses.size==2)
 check(prepare(addr6.replace(", ::/0",", fd77::/64")).directReason=="incomplete_ipv6_route")
 check(prepare(addr6.replace("Address = 10.77.0.2/32, fd77::2/128","Address = fd77::2/128")).directReason=="no_ipv4_interface")
 check(prepare(allowed6.replace("DNS = 10.77.0.1","DNS = 10.77.0.1, fd77::1")).directReason=="ipv6_dns_without_ipv6_interface")
 check(prepare(text.replace("DNS = 10.77.0.1","")).directReason=="missing_profile_dns")
 check(prepare(text.replace("DNS = 10.77.0.1","DNS = 127.0.0.1")).directReason=="unusable_profile_dns")
 check(prepare(addr6.replace("DNS = 10.77.0.1","DNS = 10.77.0.1\nMTU = 1200")).directReason=="ipv6_mtu_below_1280")
 println("AWG_DIRECT_PROFILE_IPV4_DUAL_STACK_FAIL_CLOSED_MATRIX_PASS")
 println("AWG_OFFICIAL_PROFILE_FIXTURE_PASS")
}
