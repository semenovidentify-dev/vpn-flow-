package org.olcbox.app.awglab

import android.net.Network
import android.net.VpnService
import android.os.ParcelFileDescriptor
import java.util.concurrent.atomic.AtomicLong

/**
 * JNI lab seam. Do not call it from an unprepared or superseded VpnService.
 * The caller must parse official AWG config, check current generation and
 * prepare consent. Native callbacks occur on Go threads: validity callback
 * reads immutable/atomic state only, never blocks on a UI or service mutex.
 * R8 keep rules for JNI and the exact callback method are needed at packaging.
 */
internal object AwgAndroidNative {
 init {System.loadLibrary("obhodus_awg_lab")}
 class Protector(
  private val service:VpnService,
  private val network:Network,
  private val isStillOwner:()->Boolean
 ) {
  @Suppress("unused") // JNI calls exact protect(I)Z
  fun protect(fd:Int):Boolean {
   if(fd<0||!isStillOwner())return false
   return try {
    if(!service.protect(fd))return false
    // Duplicate descriptor only to obtain a FileDescriptor without taking
    // native ownership. bindSocket binds the actual socket, not the duplicate
    // handle itself. Close only the duplicate.
    ParcelFileDescriptor.fromFd(fd).use {network.bindSocket(it.fileDescriptor)}
    isStillOwner()
   } catch(_:Exception){false}
  }
 }
 @JvmStatic private external fun nativeStart(
  uapi:String,addresses:String,dns:String,mtu:Int,user:String,password:String,protector:Protector
 ):Long
 @JvmStatic private external fun nativeStartDirect(fd:Int,uapi:String,protector:Protector):Long
 @JvmStatic private external fun nativeHandshakeMillis(id:Long):Long
 @JvmStatic private external fun nativeSent(id:Long):Long
 @JvmStatic private external fun nativeDirectRunning(id:Long):Boolean
 @JvmStatic private external fun nativePort(id:Long):Int
 @JvmStatic private external fun nativeReceived(id:Long):Long
 @JvmStatic private external fun nativeRuntimeMetrics367(id:Long):LongArray?
 @JvmStatic private external fun nativeStop(id:Long)

 class Handle internal constructor(id:Long,val port:Int,private val direct:Boolean=false):AutoCloseable{
  private val owner=AtomicLong(id)
  fun receivedBytes():Long{val current=owner.get();return if(current==0L)0L else nativeReceived(current)}
  fun sentBytes():Long{val current=owner.get();return if(current==0L||!direct)0L else nativeSent(current)}
  fun handshakeMillis():Long{val current=owner.get();return if(current==0L||!direct)0L else nativeHandshakeMillis(current)}
  fun isRunning():Boolean{val current=owner.get();return current!=0L&&(!direct||nativeDirectRunning(current))}
  fun runtimeMetrics367():LongArray?{val current=owner.get();return if(current==0L)null else nativeRuntimeMetrics367(current)}
  // Blocking native close must be joined on Dispatchers.IO before switching.
  override fun close(){val old=owner.getAndSet(0);if(old!=0L)nativeStop(old)}
 }
 fun startDirect(uapi:String,tun:ParcelFileDescriptor,protector:Protector):Handle?{
  // Duplicate and transfer only this fd; service retains original ownership.
  // Native consumes it even when the start rejects/fails.
  val fd=ParcelFileDescriptor.dup(tun.fileDescriptor).detachFd()
  val id=nativeStartDirect(fd,uapi,protector)
  return if(id==0L)null else Handle(id,0,true)
 }
 fun start(uapi:String,addresses:String,dns:String,mtu:Int,
           user:String,password:String,protector:Protector):Handle?{
  require(addresses.isNotBlank())
  val id=nativeStart(uapi,addresses,dns,mtu,user,password,protector)
  if(id==0L)return null
  val port=nativePort(id)
  if(port !in 1024..65535){nativeStop(id);return null}
  return Handle(id,port)
 }
}
