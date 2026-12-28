package org.olcbox.app.awglab

import android.content.Context
import android.net.Network
import android.net.VpnService
import android.os.ParcelFileDescriptor
import org.olcbox.app.vpn.service.engine.AwgDirectPrepared366
import org.olcbox.app.vpn.service.engine.AwgDirectPreparation367
import org.olcbox.app.vpn.service.engine.AwgDirectAddress366
import org.olcbox.app.vpn.service.engine.AwgLabBackend
import org.olcbox.app.vpn.service.engine.AwgLabHandle

object AwgAndroidBackendLab:AwgLabBackend {
 override fun hasProfile(context:Context)=try { val bytes=AwgProfileStoreLab(context).read(); bytes?.fill(0);bytes!=null }catch(_:Exception){false}
 override fun importProfile(context:Context,input:ByteArray){
  try{OfficialAwgProfileLab.validate(input);AwgProfileStoreLab(context).replaceValidated(input)}
  finally{input.fill(0)}
 }
 override fun prepareDirect(service:VpnService,network:Network,isOwner:()->Boolean):AwgDirectPreparation367{
  require(isOwner())
  val plain=AwgProfileStoreLab(service).read() ?: return AwgDirectPreparation367(null,"missing_profile")
  val prepared=try{OfficialAwgProfileLab.prepare(plain){host->val all=network.getAllByName(host)
   all.firstOrNull{it is java.net.Inet4Address}?:all.first() }} finally{plain.fill(0)}
  if(!isOwner())return AwgDirectPreparation367(null,"owner_retired")
  if(!prepared.directCompatible)return AwgDirectPreparation367(null,prepared.directReason)
  return AwgDirectPreparation367(object:AwgDirectPrepared366 {
   override val addresses=prepared.directAddresses.map{AwgDirectAddress366(it.address,it.prefix)}
   override val dns=prepared.dns.split(',').filter{it.isNotBlank()}
   override val mtu=prepared.mtu
   override val ipv6=prepared.directIPv6
   override fun start(service:VpnService,network:Network,tun:ParcelFileDescriptor,isOwner:()->Boolean):AwgLabHandle?{
    if(!isOwner())return null
    val native=AwgAndroidNative.startDirect(prepared.uapi,tun,AwgAndroidNative.Protector(service,network,isOwner))?:return null
    if(!isOwner()){native.close();return null}
    return object:AwgLabHandle{
     override val port=0
     override fun receivedBytes()=native.receivedBytes()
     override fun runtimeMetrics367()=native.runtimeMetrics367()
     override fun sentBytes()=native.sentBytes()
     override fun handshakeMillis()=native.handshakeMillis()
     override fun isRunning()=native.isRunning()
     override fun close()=native.close()
    }
   }
   override fun toString()="Direct AWG profile [redacted]"
  },null)
 }
 override fun start(service:VpnService,network:Network,user:String,pass:String,isOwner:()->Boolean):AwgLabHandle?{
  require(isOwner())
  val plain=AwgProfileStoreLab(service).read() ?: return null
  val prepared=try{OfficialAwgProfileLab.prepare(plain){host->val all=network.getAllByName(host)
   all.firstOrNull{it is java.net.Inet4Address}?:all.first() }} finally{plain.fill(0)}
  if(!isOwner())return null
  val native=AwgAndroidNative.start(prepared.uapi,prepared.addresses,prepared.dns,prepared.mtu,user,pass,
   AwgAndroidNative.Protector(service,network,isOwner))?:return null
  if(!isOwner()){native.close();return null}
  return object:AwgLabHandle {
   override val port=native.port
   override fun receivedBytes()=native.receivedBytes()
     override fun runtimeMetrics367()=native.runtimeMetrics367()
   override fun close()=native.close()
  }
 }
}
