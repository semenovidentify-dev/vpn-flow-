package org.olcbox.app.awglab

import android.content.Context
import android.net.Network
import android.net.VpnService
import org.olcbox.app.vpn.service.engine.AwgLabBackend
import org.olcbox.app.vpn.service.engine.AwgLabHandle

object AwgAndroidBackendLab:AwgLabBackend {
 override fun hasProfile(context:Context)=try { val bytes=AwgProfileStoreLab(context).read(); bytes?.fill(0);bytes!=null }catch(_:Exception){false}
 override fun importProfile(context:Context,input:ByteArray){
  try{OfficialAwgProfileLab.validate(input);AwgProfileStoreLab(context).replaceValidated(input)}
  finally{input.fill(0)}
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
   override fun close()=native.close()
  }
 }
}
