package org.olcbox.app.vpn

import android.net.ConnectivityManager
import android.net.VpnService
import android.os.Build
import java.net.InetAddress
import java.net.InetSocketAddress

/**
 * Must be called for a NEW ORIGINAL TUN 5-tuple, before NAT/mapdns or SOCKS.
 * No global package enumeration. The caller must declare a package visibility
 * query for com.google.android.youtube and invalidate cached UID on replacement.
 * UNKNOWN never selects direct Wi-Fi.
 */
internal class YoutubeUidClassifier353(private val service: VpnService) {
    companion object { const val UNKNOWN=-1 }
    private var youtubeUid: Int?=null
    fun resolveInstalledUid(): Int? {
        youtubeUid=try {
            val manager=service.packageManager
            val uid=manager.getApplicationInfo(YoutubeLocalPolicy.YOUTUBE_PACKAGE,0).uid
            // A shared UID cannot distinguish two apps.
            uid.takeIf { manager.getPackagesForUid(uid)?.toSet()==setOf(YoutubeLocalPolicy.YOUTUBE_PACKAGE) }
        } catch (_: Exception) { null }
        return youtubeUid
    }
    fun clear(){youtubeUid=null}
    fun originalConnectionUid(protocol: Int, source: ByteArray, sourcePort: Int, destination: ByteArray, destinationPort: Int): Int {
        if(Build.VERSION.SDK_INT < Build.VERSION_CODES.Q || youtubeUid==null || (protocol!=6 && protocol!=17))return UNKNOWN
        if((source.size!=4 && source.size!=16) || destination.size!=source.size || sourcePort !in 1..65535 || destinationPort !in 1..65535)return UNKNOWN
        return try{
            val cm=service.getSystemService(ConnectivityManager::class.java)
            cm.getConnectionOwnerUid(protocol,InetSocketAddress(InetAddress.getByAddress(source),sourcePort),
                InetSocketAddress(InetAddress.getByAddress(destination),destinationPort)).takeIf{it>=0}?:UNKNOWN
        }catch(_:RuntimeException){UNKNOWN}catch(_: java.net.UnknownHostException){UNKNOWN}
    }
}
