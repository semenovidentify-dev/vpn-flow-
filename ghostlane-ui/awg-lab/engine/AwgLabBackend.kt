package org.olcbox.app.vpn.service.engine

import android.net.Network
import android.net.VpnService
import android.content.Context

/** Android application bridge; the core module never sees the imported secret. */
interface AwgLabHandle : AutoCloseable {
    val port:Int
    fun receivedBytes():Long
}
interface AwgLabBackend {
    fun hasProfile(context:Context):Boolean
    fun importProfile(context:Context, input:ByteArray)
    fun start(service:VpnService, network:Network, user:String, pass:String, isOwner:()->Boolean):AwgLabHandle?
}

internal object AwgLabBackendAccess {
    val backend:AwgLabBackend? by lazy {
        runCatching { Class.forName("org.olcbox.app.awglab.AwgAndroidBackendLab")
            .getField("INSTANCE").get(null) as AwgLabBackend }.getOrNull()
    }
}
