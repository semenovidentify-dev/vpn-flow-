package org.olcbox.app.awglab

import org.amnezia.awg.config.Config
import org.amnezia.awg.config.InetEndpoint
import org.amnezia.awg.config.Peer
import java.io.ByteArrayInputStream
import java.io.InputStreamReader
import java.net.InetAddress
import java.nio.charset.CodingErrorAction

/**
 * Parser adapter using exact official AWG Android Config, Interface and Peer
 * implementations. One-peer profiles keep IPv4 full route; native direct also supports qualified IPv6.
 * Never log parser exceptions: official exceptions can include a private key.
 */
internal object OfficialAwgProfileLab {
 const val MAX_BYTES = 64 * 1024
 data class DirectAddress(val address:String,val prefix:Int)
 class Prepared(
  val uapi:String,
  val addresses:String,
  val dns:String,
  val mtu:Int,
  val directAddresses:List<DirectAddress>,
  val directIPv6:Boolean,
  val directReason:String?
 ) {
  val directCompatible:Boolean get()=directReason==null
  override fun toString()="Prepared AWG profile [redacted]"
 }
 private fun parse(bytes:ByteArray):Config {
  require(bytes.size in 1..MAX_BYTES){"Недопустимый размер профиля"}
  val cfg=try{
   val decoder=Charsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
   InputStreamReader(ByteArrayInputStream(bytes),decoder).buffered().use {Config.parse(it)}
  }catch(_:Exception){throw IllegalArgumentException("Неверный формат профиля AmneziaWG")}
  val iface=cfg.getInterface()
  require(iface.addresses.isNotEmpty()){"В профиле нет адреса интерфейса"}
  // Existing Obhodus app settings must remain the source of truth. Do not
  // silently ignore an imported alternative app list.
  require(iface.includedApplications.isEmpty()&&iface.excludedApplications.isEmpty()){
   "Профиль содержит отдельный список приложений; используйте общие настройки Обходуса"
  }
  require(cfg.peers.size==1){"Лабораторная версия поддерживает один peer"}
  val peer=cfg.peers.single()
  require(peer.endpoint.isPresent&&peer.endpoint.get().port in 1..65535){
   "В профиле нет корректного адреса сервера"
  }
  require(peer.allowedIps.any{it.address.address.size==4&&it.mask==0}){
   "Лабораторная версия требует IPv4-маршрут 0.0.0.0/0"
  }
  require(iface.mtu.orElse(1280) in 576..9000){"Недопустимый MTU"}
  return cfg
 }
 fun validate(bytes:ByteArray){parse(bytes)}
 /**
  * Caller passes resolver bound to selected physical Network.getAllByName.
  * Numeric endpoint is reconstructed using official peer builder; the official
  * toAwgUserspaceString must not resolve an unpinned hostname itself.
  */
 fun prepare(bytes:ByteArray,resolve:(String)->InetAddress):Prepared{
  val cfg=parse(bytes);val iface=cfg.getInterface();val peer=cfg.peers.single()
  val original=peer.endpoint.get()
  val host=original.host.removePrefix("[").removeSuffix("]")
  val address=try{resolve(host)}catch(_:Exception){throw IllegalArgumentException("Не удалось разрешить адрес сервера AmneziaWG")}
  require(!address.isAnyLocalAddress&&!address.isMulticastAddress&&!address.isLinkLocalAddress){"Некорректный адрес сервера"}
  val literal=address.hostAddress?.substringBefore('%')?:throw IllegalArgumentException("Некорректный адрес сервера")
  val endpoint=if(literal.contains(':'))"[$literal]:${original.port}" else "$literal:${original.port}"
  val pinned=try {
   val builder=Peer.Builder().setPublicKey(peer.publicKey).addAllowedIps(peer.allowedIps)
    .setEndpoint(InetEndpoint.parse(endpoint))
   peer.preSharedKey.ifPresent {builder.setPreSharedKey(it)}
   peer.persistentKeepalive.ifPresent {builder.setPersistentKeepalive(it)}
   Config.Builder().setInterface(iface).addPeer(builder.build()).build()
  }catch(_:Exception){throw IllegalArgumentException("Не удалось подготовить профиль")}
  val uapi=pinned.toAwgUserspaceString()
  require(uapi.lineSequence().count{it.startsWith("endpoint=")}==1&&
   uapi.lineSequence().any{it=="endpoint=$endpoint"}){"Адрес AmneziaWG не закреплён"}
  val ipv4Address=iface.addresses.any{it.address.address.size==4}
  val ipv6Address=iface.addresses.any{it.address.address.size==16}
  val ipv6FullRoute=peer.allowedIps.any{it.address.address.size==16&&it.mask==0}
  val invalidAddress=iface.addresses.any{it.address.isAnyLocalAddress||it.address.isLoopbackAddress||it.address.isMulticastAddress||it.address.isLinkLocalAddress}
  val unusableDns=iface.dnsServers.any{it.isAnyLocalAddress||it.isLoopbackAddress||it.isMulticastAddress||it.isLinkLocalAddress}
  val mtu=iface.mtu.orElse(1280)
  // An extra ::/0 AllowedIPs on an IPv4-only profile is common and harmless:
  // no IPv6 address/route/DNS is admitted to Android TUN, so IPv6 stays blocked.
  // If an IPv6 address exists, admit it only with a full IPv6 route and usable MTU.
  val reason=when{
   !ipv4Address->"no_ipv4_interface"
   invalidAddress->"invalid_interface_family"
   iface.dnsServers.isEmpty()->"missing_profile_dns"
   unusableDns->"unusable_profile_dns"
   ipv6Address&&!ipv6FullRoute->"incomplete_ipv6_route"
   ipv6Address&&mtu<1280->"ipv6_mtu_below_1280"
   !ipv6Address&&iface.dnsServers.any{it.address.size==16}->"ipv6_dns_without_ipv6_interface"
   else->null
  }
  return Prepared(
   uapi=uapi,
   addresses=iface.addresses.joinToString(","){it.address.hostAddress.substringBefore('%')},
   dns=iface.dnsServers.joinToString(","){it.hostAddress.substringBefore('%')},
   mtu=mtu,
   directAddresses=iface.addresses.map{DirectAddress(it.address.hostAddress.substringBefore('%'),it.mask)},
   directIPv6=ipv6Address&&ipv6FullRoute,
   directReason=reason
  )
 }
}
