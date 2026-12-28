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
}
data class AwgDirectAddress366(val address:String,val prefix:Int)
interface AwgDirectPrepared366 {
    val addresses:List<AwgDirectAddress366>
    val dns:List<String>
    val mtu:Int
    fun start(service:VpnService,network:Network,tun:ParcelFileDescriptor,isOwner:()->Boolean):AwgLabHandle?
}
interface AwgLabBackend {
    fun hasProfile(context:Context):Boolean
    fun importProfile(context:Context, input:ByteArray)
    fun start(service:VpnService, network:Network, user:String, pass:String, isOwner:()->Boolean):AwgLabHandle?
    fun prepareDirect(service:VpnService,network:Network,isOwner:()->Boolean):AwgDirectPrepared366?=null
}

internal object AwgLabBackendAccess {
    val backend:AwgLabBackend? by lazy {
        runCatching { Class.forName("org.olcbox.app.awglab.AwgAndroidBackendLab")
            .getField("INSTANCE").get(null) as AwgLabBackend }.getOrNull()
    }
}
