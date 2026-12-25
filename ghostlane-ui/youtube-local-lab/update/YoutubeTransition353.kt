package org.olcbox.app.vpn

/** State shared only between the existing connectivity callback and HEV's
 * per-new-flow selector. The disabled path never constructs this object.
 * Snapshot is immutable; writes are serialized; the fast path only reads it.
 * No scope, mutex suspend, network query, polling, timers or WakeLock here. */
internal class YoutubeTransition353(
    private val revokeLocal: () -> Unit
) {
    internal data class Ticket(val generation: Long,val network: DpiNetwork)
    internal data class State(
        val generation: Long = 0,
        val network: DpiNetwork = DpiNetwork(DpiPhysical.Unknown,null,false),
        val pending: Boolean = true,
        val youtubeUid: Int? = null,
        val rtcRequested: Boolean = true,
        val rtcAllowed: Boolean = false,
        val rtcReady: Boolean = false,
        val localReady: Boolean = false,
        val appOnly: Boolean = false,
        val systemAlwaysOn: Boolean = false,
        val lockdown: Boolean = false,
        val localFailed: Boolean = false,
        val foreignOwner: Boolean = false
    ) {
        val inputs = DpiInputs(true,network,youtubeUid,foreignOwner,systemAlwaysOn,lockdown,
            rtcRequested,rtcAllowed,rtcReady,localReady,localFailed)
    }
    @Volatile private var current=State()
    fun read():State=current
    @Synchronized fun begin(network: DpiNetwork,uid:Int?,rtcRequested:Boolean,
        rtcAllowed:Boolean,alwaysOn:Boolean,lockdown:Boolean,foreignOwner:Boolean,manualRetry:Boolean=false):Ticket {
        val old=current
        // First fence new flows, then synchronously revoke native admission.
        // Old protected sockets keep their immutable WiFi handle.
        current=State(old.generation+1,network,true,uid,rtcRequested,rtcAllowed,
            false,false,false,alwaysOn,lockdown,
            localFailed=!manualRetry && old.localFailed && old.network==network,
            foreignOwner=foreignOwner)
        revokeLocal()
        return Ticket(current.generation,network)
    }
    @Synchronized fun fence() {
        val old=current
        current=old.copy(generation=old.generation+1,pending=true,rtcReady=false,localReady=false)
        revokeLocal()
    }
    @Synchronized fun lost(handle:Long?=null) {
        val old=current
        if(handle!=null && old.network.handle!=handle)return
        current=old.copy(generation=old.generation+1,
            network=DpiNetwork(DpiPhysical.Unknown,null,false),pending=true,
            rtcReady=false,localReady=false)
        revokeLocal()
    }
    @Synchronized fun target(ticket:Ticket): DpiTarget =
        if(valid(ticket)) YoutubeLocalPolicy.desired(current.inputs) else DpiTarget.Hold
    private fun valid(ticket:Ticket):Boolean =
        ticket.generation==current.generation && ticket.network==current.network
    @Synchronized fun ready(ticket:Ticket,appOnly:Boolean,local:Boolean,rtc:Boolean):Boolean {
        if(!valid(ticket))return false
        val s=current
        if(local && (s.localFailed || s.network.kind!=DpiPhysical.Wifi || !s.network.validated ||
            s.network.handle==null || s.network.handle==0L || s.systemAlwaysOn || s.lockdown || s.foreignOwner || s.youtubeUid==null))return false
        if(rtc && (!s.rtcAllowed || s.foreignOwner))return false
        if(appOnly && (s.systemAlwaysOn || s.lockdown || s.youtubeUid==null))return false
        current=s.copy(pending=false,localReady=local,rtcReady=rtc,appOnly=appOnly)
        return true
    }
    @Synchronized fun localFailure(ticket:Ticket):Boolean {
        if(!valid(ticket))return false
        current=current.copy(pending=true,localReady=false,localFailed=true,rtcReady=false)
        revokeLocal()
        return true
    }
    /** A TUN run never inherits a later session's permission merely because
     * it has not returned yet. Old callback always drops all flows on mismatch.
     * App-only mode cannot fall back to a general-purpose baseline SOCKS port. */
    fun select(runGeneration:Long,owner:Int?,protocol:Int,destPort:Int,forceReady:Boolean):DpiFlow {
        val s=current
        if(s.generation!=runGeneration || s.pending || s.foreignOwner)return DpiFlow.Hold
        val route=YoutubeLocalPolicy.route(s.inputs,if(s.appOnly)s.youtubeUid else owner)
        return when(route) {
            DpiFlow.LocalWifi -> when {
                protocol==6 -> DpiFlow.LocalWifi
                protocol==17 && destPort==443 -> DpiFlow.LocalWifi
                forceReady && s.rtcAllowed && s.rtcReady -> DpiFlow.Rtc
                else -> DpiFlow.Hold
            }
            DpiFlow.Rtc -> if(forceReady && s.rtcReady)DpiFlow.Rtc else DpiFlow.Hold
            DpiFlow.Baseline -> if(s.appOnly)DpiFlow.Hold else DpiFlow.Baseline
            DpiFlow.Hold -> DpiFlow.Hold
        }
    }
}
