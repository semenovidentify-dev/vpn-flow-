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
 * implementations. Only first-stage full-IPv4 one-peer profiles supported.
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
  val directCompatible:Boolean
 ) {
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
  return Prepared(
   uapi=uapi,
   addresses=iface.addresses.joinToString(","){it.address.hostAddress.substringBefore('%')},
   dns=iface.dnsServers.joinToString(","){it.hostAddress.substringBefore('%')},
   mtu=iface.mtu.orElse(1280),
   directAddresses=iface.addresses.map{DirectAddress(it.address.hostAddress.substringBefore('%'),it.mask)},
   directCompatible=iface.addresses.all{it.address.address.size==4} &&
       iface.dnsServers.isNotEmpty() && iface.dnsServers.all{it.address.size==4} &&
       peer.allowedIps.all{it.address.address.size==4}
  )
 }
}
