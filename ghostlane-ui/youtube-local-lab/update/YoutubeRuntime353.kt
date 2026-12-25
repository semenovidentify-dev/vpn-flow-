package org.olcbox.app.vpn

import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.VpnService
import java.security.SecureRandom

/** Lazily constructed for a deliberate enabled VPN session. Owns no callback or
 * coroutine scope. Existing OlcboxVpnService serializes suspend operations
 * with its tunnelMutex and calls lost() synchronously in its network callback.
 */
internal class YoutubeRuntime353(
    private val service: VpnService,
    onUnexpectedExit: (Long) -> Unit,
    onMediaTransport: (Long,Long)->Unit = {_,_->}
) {
    private val dpi=YoutubeDpiSession353(service,onUnexpectedExit,onMediaTransport)
    val transitions=YoutubeTransition353{dpi.revoke()}
    val classifier=YoutubeUidClassifier353(service)
    @Volatile private var endpoint:YoutubeDpiSession353.Endpoint?=null
    @Volatile var activeProgram:TypedDpiProgram?=null
        private set
    private val cm=service.getSystemService(ConnectivityManager::class.java)
    fun physicalNetwork(network:Network?):DpiNetwork {
        val n=network?:return DpiNetwork(DpiPhysical.Unknown,null,false)
        val cap=cm.getNetworkCapabilities(n)?:return DpiNetwork(DpiPhysical.Unknown,null,false)
        val physical=cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
        val kind=when {
            !physical->DpiPhysical.Unknown
            cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)->DpiPhysical.Wifi
            cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)->DpiPhysical.Cellular
            else->DpiPhysical.Other
        }
        return DpiNetwork(kind,n.networkHandle, physical &&
            cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) &&
            cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET))
    }
    fun revoke(network:Network?=null) {transitions.lost(network?.networkHandle)}
    suspend fun stop() {dpi.stop();endpoint=null;activeProgram=null}
    suspend fun startLocal(ticket:YoutubeTransition353.Ticket,network:Network,
        program:TypedDpiProgram=TypedDpiProgram.builtIn(),probe:Boolean=false):Boolean {
        if(transitions.read().generation!=ticket.generation || physicalNetwork(network)!=ticket.network)return false
        if(endpoint!=null)return false
        val e=dpi.start(network,program,probe)?:return false
        if(transitions.read().generation!=ticket.generation || physicalNetwork(network)!=ticket.network){
            dpi.stop();return false
        }
        endpoint=e;activeProgram=program
        return true
    }
    fun endpoint(ticket:YoutubeTransition353.Ticket): YoutubeDpiSession353.Endpoint? =
        endpoint?.takeIf{transitions.read().generation==ticket.generation}
    /** Credentials for the existing authenticated RTC server, never persisted
     * and not the user's saved proxy credentials; generated only on enabled runs. */
    fun rtcCredentials():Pair<String,String> {
        val rng=SecureRandom()
        fun hex(bytes:Int):String {
            val a=ByteArray(bytes);rng.nextBytes(a)
            return a.joinToString(""){ "%02x".format(it.toInt() and 255) }.also{a.fill(0)}
        }
        return "obd-ytrtc-v1-"+hex(16) to hex(32)
    }
}
