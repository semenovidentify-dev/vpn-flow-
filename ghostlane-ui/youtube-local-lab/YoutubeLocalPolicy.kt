package org.olcbox.app.vpn

/** Pure lab contract; no Android framework, coroutines, timers, storage or JNI. */
internal enum class DpiPhysical { Wifi, Cellular, Other, Unknown }
internal enum class DpiTarget { Baseline, WifiYoutubeOnly, WifiWithRtc, Rtc, Hold, ForeignOwner }
internal enum class DpiFlow { Baseline, LocalWifi, Rtc, Hold }
internal data class DpiNetwork(val kind: DpiPhysical, val handle: Long?, val validated: Boolean)
internal data class DpiInputs(
    val enabled: Boolean,
    val network: DpiNetwork,
    val youtubeUid: Int?,
    val foreignVpn: Boolean,
    val systemAlwaysOn: Boolean,
    val lockdown: Boolean,
    val rtcRequested: Boolean,
    val rtcAllowed: Boolean,
    val rtcReady: Boolean,
    val localReady: Boolean,
    val localFailedForGeneration: Boolean
)
internal object YoutubeLocalPolicy {
    const val YOUTUBE_PACKAGE = "com.google.android.youtube"
    fun desired(i: DpiInputs): DpiTarget {
        if (!i.enabled) return DpiTarget.Baseline
        if (i.foreignVpn) return DpiTarget.ForeignOwner // never prepare/steal another VPN
        val rtc = if (i.rtcAllowed) DpiTarget.Rtc else DpiTarget.Hold
        if (i.systemAlwaysOn || i.lockdown) return rtc // never replace Android's full tunnel with an app-only TUN
        if (i.youtubeUid == null || i.youtubeUid < 0) return rtc
        if (i.network.kind != DpiPhysical.Wifi || !i.network.validated ||
            i.network.handle == null || i.network.handle == 0L || i.localFailedForGeneration) return rtc
        return if(i.rtcRequested) DpiTarget.WifiWithRtc else DpiTarget.WifiYoutubeOnly
    }
    /** For a shared TUN, UID must come from the original tuple before HEV
     * elides it. In an allowlist-only TUN use the known allowed UID.
     * Unknown UID must never enter direct local egress. */
    fun route(i: DpiInputs, ownerUid: Int?): DpiFlow {
        if (!i.enabled) return DpiFlow.Baseline
        val target = desired(i)
        if (target == DpiTarget.ForeignOwner) return DpiFlow.Hold
        if (i.youtubeUid == null || ownerUid != i.youtubeUid) {
            return if (ownerUid == null || ownerUid < 0) {
                if (i.rtcAllowed && i.rtcReady) DpiFlow.Rtc else DpiFlow.Hold
            } else DpiFlow.Baseline
        }
        return when(target) {
            DpiTarget.WifiYoutubeOnly, DpiTarget.WifiWithRtc ->
                if(i.localReady) DpiFlow.LocalWifi else if(i.rtcAllowed && i.rtcReady) DpiFlow.Rtc else DpiFlow.Hold
            DpiTarget.Rtc -> if(i.rtcAllowed && i.rtcReady) DpiFlow.Rtc else DpiFlow.Hold
            else -> DpiFlow.Hold
        }
    }
}
/** One bounded local attempt per observed physical Wi-Fi generation. No retries
 * from status notifications. A deliberate toggle/retry or new validated handle
 * permits the next attempt; a lost network invalidates the old generation. */
internal class DpiStartFence {
    private var observed : Long? = null
    private var attempted = false
    private var generation = 0L
    fun observe(network: DpiNetwork): Long {
        val wifi = network.handle?.takeIf { it != 0L && network.kind == DpiPhysical.Wifi && network.validated }
        if(wifi != observed) {
            observed = wifi
            generation++
            attempted = false
        }
        return generation
    }
    fun mayStart(token: Long): Boolean = observed != null && token == generation && !attempted
    fun accept(token: Long): Boolean {
        if(!mayStart(token)) return false
        attempted = true
        return true
    }
    fun stillValid(token: Long): Boolean = token == generation && observed != null
    fun userRetry() { attempted = false }
    fun disarm() { observed=null; generation++; attempted=false }
}
