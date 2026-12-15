@file:Suppress("UNUSED_PARAMETER", "PropertyName")
package org.olcbox.app.vpn

import kotlinx.coroutines.*
import kotlin.coroutines.CoroutineContext
import kotlin.coroutines.resume
import java.util.PriorityQueue

// A deterministic single-threaded clock. No Android sockets or sleeping.
@OptIn(InternalCoroutinesApi::class)
private class Clock : CoroutineDispatcher(), Delay {
    private data class Event(val ms: Long, val order: Int, val run: Runnable)
    private val q = PriorityQueue(compareBy(Event::ms, Event::order))
    var ms = 0L
    private var order = 0

    override fun dispatch(context: CoroutineContext, block: Runnable) {
        q.add(Event(ms, order++, block))
    }

    override fun scheduleResumeAfterDelay(timeMillis: Long, continuation: CancellableContinuation<Unit>) {
        q.add(Event(ms + timeMillis, order++) {
            if (continuation.isActive) continuation.resume(Unit)
        })
    }

    override fun invokeOnTimeout(timeMillis: Long, block: Runnable, context: CoroutineContext): DisposableHandle {
        val event = Event(ms + timeMillis, order++, block)
        q.add(event)
        return DisposableHandle { q.remove(event) }
    }

    fun to(at: Long) {
        require(at >= ms)
        while (q.isNotEmpty() && q.peek().ms <= at) {
            val event = q.remove()
            ms = event.ms
            event.run.run()
        }
        ms = at
    }
}

private data class Network(val index: Int) {
    fun transportOrNull() = UpstreamTransport.Cellular
}
private class NetworkCapabilities { fun isUsableUpstream() = true }
private class ConnectivityManager {
    open class NetworkCallback {
        open fun onAvailable(network: Network) {}
        open fun onLost(network: Network) {}
        open fun onCapabilitiesChanged(network: Network, caps: NetworkCapabilities) {}
    }
    fun getNetworkCapabilities(network: Network): NetworkCapabilities? = NetworkCapabilities()
}
private sealed interface VpnStatus {
    object Connected : VpnStatus
    object Reconnecting : VpnStatus
}
private object Log { fun i(tag: String, text: String) {} }

private class Fixture {
    private val clock = Clock()
    private val scope = CoroutineScope(clock + SupervisorJob())
    private var generation = 1L
    private var recoveryRequestedForGeneration = 0L
    private var reconnectAttempt = 0
    private var currentNetwork: Network? = null
    private var currentNetworkTransport: UpstreamTransport? = null
    private var recoveryJob: Job? = null
    private var startupJob: Job? = null
    private var networkLossJob: Job? = null
    private val connectivityManager = ConnectivityManager()
    private val OlcboxVpnState = object {
        val status = object { var value: VpnStatus = VpnStatus.Reconnecting }
    }
    private val engine = object { fun networkChanged() = false }
    private fun findActiveUpstreamNetwork(excluded: Network? = null) = available?.takeUnless { it == excluded }
    private fun updateUnderlyingNetwork(network: Network?) { currentNetwork = network }
    private fun setStatus(s: VpnStatus) { OlcboxVpnState.status.value = s }
    private fun updateNotification(text: String) {}
    private fun addLog(text: String) {}
    private fun unbindProcessFromNetwork() {}
    private fun getNetName(network: Network) = "Mobile"
    private fun isBenignWifiRefresh(a: UpstreamTransport?, b: UpstreamTransport?) = false
    private var available: Network? = null
    private val starts = mutableListOf<Pair<Long, Int?>>()

    // Stop at the restart boundary. Model only offline re-arming and outdating
    // old jobs. Never claim these times include ICE or establishment.
    private fun startTunnel(isMigration: Boolean, forceFullRestart: Boolean = false) {
        starts.add(clock.ms to available?.index)
        networkLossJob?.cancel()
        recoveryJob?.cancel()
        generation++
        updateUnderlyingNetwork(available)
        if (available == null) scheduleTransportRetry(generation, "offline", NETWORK_RETRY_BASE_DELAY_MS)
    }

    // SERVICE_MEMBERS

    fun replay(case: String): List<Pair<Long, Int?>> {
        val first = Network(1)
        val next = Network(2)
        fun arrived(n: Network) { available = n; networkCallback.onAvailable(n) }
        fun lost() { available = null; networkCallback.onLost(first) }
        scheduleTransportRetry(generation, "offline", NETWORK_RETRY_BASE_DELAY_MS)
        clock.to(0)
        arrived(first)
        clock.to(500)
        when (case) {
            "steady" -> Unit
            "other" -> networkCallback.onLost(next)
            "replaced" -> { lost(); clock.to(2000); arrived(next) }
            "same" -> { lost(); clock.to(2000); arrived(first) }
            "offline" -> lost()
            "fallback" -> { lost(); clock.to(2000); available = next }
            "stopped" -> { lost(); clock.to(1000); generation++ }
            "early" -> { lost(); clock.to(850); arrived(next) }
            "failure" -> { lost(); requestTransportRecovery("RTC failed", false) }
            else -> error(case)
        }
        clock.to(6000)
        scope.cancel()
        clock.to(6500)
        return starts
    }
}

// SERVICE_HELPERS

fun main() {
    val updated = UPDATED
    val expected = mapOf(
        "steady" to listOf(1500L to 1),
        "other" to listOf(1500L to 1),
        "replaced" to if (updated) listOf(3500L to 2) else listOf(1500L to null, 3500L to 2),
        "same" to if (updated) listOf(2000L to 1) else listOf(1500L to null, 3500L to 1),
        "offline" to listOf((if (updated) 3000L else 1500L) to null),
        "fallback" to if (updated) listOf(4500L to 2) else listOf(1500L to null),
        "stopped" to emptyList(),
        "early" to listOf(2350L to 2),
        "failure" to listOf(500L to null)
    )
    for ((name, wanted) in expected) {
        val actual = Fixture().replay(name)
        println("SERVICE_332 updated=$updated case=$name starts=$actual")
        check(wanted == actual) { "expected $wanted" }
    }
}
