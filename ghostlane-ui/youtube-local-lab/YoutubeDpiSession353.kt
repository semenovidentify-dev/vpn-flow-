package org.olcbox.app.vpn

import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.VpnService
import android.os.Handler
import android.os.Looper
import java.security.SecureRandom
import java.util.concurrent.atomic.AtomicLong
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Lab Android adapter, owned by the existing OlcboxVpnService. No second
 * Service, callbacks, poller, WakeLock or eagerly loaded library.
 * Caller must hold the TUN during transitions and route only proven YouTube UID.
 * An onLost() invokes revoke() immediately, then stop() off main.
 */
internal class YoutubeDpiSession353(
    private val service: VpnService,
    private val onUnexpectedExit: (Long) -> Unit
) {
    internal data class Endpoint(val port: Int,val username: String,val password: String,val generation: Long) {
        override fun toString(): String = "YouTube local endpoint generation=$generation"
    }
    private val mutex=Mutex()
    private val generation=AtomicLong(0)
    @Volatile private var loaded=false
    @Volatile private var activeGeneration=0L
    private var endpoint: Endpoint?=null
    private val main=Handler(Looper.getMainLooper())
    private fun wifiValidated(network: Network): Boolean {
        val cm=service.getSystemService(ConnectivityManager::class.java)
        val caps=cm.getNetworkCapabilities(network)?:return false
        return caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }
    private fun hex(rng: SecureRandom,bytes: Int): String {
        val alphabet="0123456789abcdef"
        val data=ByteArray(bytes);rng.nextBytes(data)
        return buildString(bytes*2){for(b in data){val v=b.toInt() and 255;append(alphabet[v ushr 4]);append(alphabet[v and 15])}}.also{data.fill(0)}
    }
    suspend fun start(network: Network): Endpoint? = mutex.withLock {
        if(endpoint!=null) return@withLock null
        val token=generation.incrementAndGet()
        try { withContext(Dispatchers.IO) {
            if(!wifiValidated(network)) return@withContext null
            try {
                if(!loaded){System.loadLibrary("obhodus_youtube_dpi");loaded=true}
                val rng=SecureRandom()
                val user=hex(rng,16);val password=hex(rng,32)
                activeGeneration=token
                val port=nativeStart(service,network.networkHandle,token,user,password)
                if(port<=0 || token!=generation.get() || !wifiValidated(network)) {
                    if(port>0){nativeRevoke();nativeStop()}
                    activeGeneration=0L
                    return@withContext null
                }
                Endpoint(port,user,password,token).also{endpoint=it}
            } catch(_: LinkageError) {
                activeGeneration=0L
                null
            } catch(_: RuntimeException) {
                if(loaded && activeGeneration==token)runCatching{nativeRevoke();nativeStop()}
                activeGeneration=0L
                null
            }
        } } catch (cancelled: CancellationException) {
            revoke()
            withContext(NonCancellable + Dispatchers.IO) {
                if(loaded && activeGeneration!=0L)nativeStop()
                endpoint=null;activeGeneration=0L
            }
            throw cancelled
        }
    }
    /** Does not take the coroutine mutex, allocate or block on DNS/native join. */
    fun revoke() {
        generation.incrementAndGet()
        if(loaded && activeGeneration!=0L)nativeRevoke()
    }
    suspend fun stop() {
        revoke()
        withContext(NonCancellable) { mutex.withLock {
            withContext(Dispatchers.IO) {
                if(loaded && activeGeneration!=0L)nativeStop()
                endpoint=null;activeGeneration=0L
            }
        } }
    }
    // Called on the loop thread. A stopped/stale generation cannot trigger RTC.
    @Suppress("unused")
    private fun onNativeDpiEnded(token: Long) {
        main.post {
            if(activeGeneration==token && generation.get()==token)onUnexpectedExit(token)
        }
    }
    private external fun nativeStart(service: VpnService,network: Long,generation: Long,user: String,password: String): Int
    private external fun nativeRevoke()
    private external fun nativeStop()
}
