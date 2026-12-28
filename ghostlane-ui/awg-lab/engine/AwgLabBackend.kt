package org.olcbox.app.vpn.service.engine

import android.net.Network
import android.net.VpnService
import android.content.Context
import android.os.ParcelFileDescriptor

/** Android application bridge; the core module never sees the imported secret. */
interface AwgLabHandle : AutoCloseable {
    val port:Int
    fun receivedBytes():Long
    fun sentBytes():Long=0L
    fun handshakeMillis():Long=0L
    fun isRunning():Boolean=true
    fun runtimeMetrics367():LongArray?=null
}
data class AwgDirectAddress366(val address:String,val prefix:Int)
interface AwgDirectPrepared366 {
    val addresses:List<AwgDirectAddress366>
    val dns:List<String>
    val mtu:Int
    val ipv6:Boolean
    fun start(service:VpnService,network:Network,tun:ParcelFileDescriptor,isOwner:()->Boolean):AwgLabHandle?
}
data class AwgDirectPreparation367(val profile:AwgDirectPrepared366?,val reason:String?)
interface AwgLabBackend {
    fun hasProfile(context:Context):Boolean
    fun importProfile(context:Context, input:ByteArray)
    fun start(service:VpnService, network:Network, user:String, pass:String, isOwner:()->Boolean):AwgLabHandle?
    fun prepareDirect(service:VpnService,network:Network,isOwner:()->Boolean):AwgDirectPreparation367=AwgDirectPreparation367(null,"backend_unavailable")
}

internal object AwgLabBackendAccess {
    val backend:AwgLabBackend? by lazy {
        runCatching { Class.forName("org.olcbox.app.awglab.AwgAndroidBackendLab")
            .getField("INSTANCE").get(null) as AwgLabBackend }.getOrNull()
    }
}
