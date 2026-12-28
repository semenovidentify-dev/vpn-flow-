package org.olcbox.app.ui.features.home

internal enum class AdaptiveRoute369 { Wifi, Lte, Legacy }
internal enum class AdaptiveAction369 { Start, Stop, Cancel, Configure, Wait, NoNetwork }
internal data class AdaptiveChoice369(val route:AdaptiveRoute369?, val action:AdaptiveAction369, val active:Boolean=false, val failed:Boolean=false)

/** A single physical route is snapshotted independently of owned session state.
 * Ownership wins over a newly selected physical route; stopping/ambiguous state
 * never becomes an implicit start. Active requires genuine global VPN proof. */
internal fun adaptiveChoice369(wifi:ObhodusPhase,lte:ObhodusPhase,global:ObhodusPhase,
    effective:AdaptiveRoute369?,wifiReady:Boolean?,lteReady:Boolean):AdaptiveChoice369 {
    val owner=when {
        wifi!=ObhodusPhase.Disconnected && lte!=ObhodusPhase.Disconnected -> null
        wifi!=ObhodusPhase.Disconnected -> AdaptiveRoute369.Wifi
        lte!=ObhodusPhase.Disconnected -> AdaptiveRoute369.Lte
        else -> null
    }
    if(global==ObhodusPhase.Stopping||wifi==ObhodusPhase.Stopping||lte==ObhodusPhase.Stopping)
        return AdaptiveChoice369(owner,AdaptiveAction369.Wait)
    if(wifi!=ObhodusPhase.Disconnected&&lte!=ObhodusPhase.Disconnected)
        return AdaptiveChoice369(null,AdaptiveAction369.Cancel)
    val ownedPhase=when(owner){AdaptiveRoute369.Wifi->wifi;AdaptiveRoute369.Lte->lte;else->global}
    if(owner!=null||global==ObhodusPhase.Connected||global==ObhodusPhase.Connecting||global==ObhodusPhase.Reconnecting){
        val route=owner?:AdaptiveRoute369.Legacy
        if(ownedPhase==ObhodusPhase.Failed||global==ObhodusPhase.Failed)
            return AdaptiveChoice369(route,AdaptiveAction369.Stop,failed=true)
        if(ownedPhase==ObhodusPhase.Connected&&global==ObhodusPhase.Connected)
            return AdaptiveChoice369(route,AdaptiveAction369.Stop,active=true)
        return AdaptiveChoice369(route,AdaptiveAction369.Cancel)
    }
    if(effective==null||effective==AdaptiveRoute369.Legacy) return AdaptiveChoice369(null,AdaptiveAction369.NoNetwork,failed=global==ObhodusPhase.Failed)
    val ready=if(effective==AdaptiveRoute369.Wifi)wifiReady else lteReady
    if(ready==null)return AdaptiveChoice369(effective,AdaptiveAction369.Wait)
    return AdaptiveChoice369(effective,if(ready)AdaptiveAction369.Start else AdaptiveAction369.Configure,failed=global==ObhodusPhase.Failed)
}

/** The primary, timer and artwork derive from this same globally confirmed choice. */
internal fun adaptiveDisplayPhase369(choice:AdaptiveChoice369,global:ObhodusPhase,
    wifi:ObhodusPhase,lte:ObhodusPhase):ObhodusPhase=when {
    global==ObhodusPhase.Stopping||wifi==ObhodusPhase.Stopping||lte==ObhodusPhase.Stopping -> ObhodusPhase.Stopping
    choice.active -> ObhodusPhase.Connected
    choice.failed -> ObhodusPhase.Failed
    choice.action==AdaptiveAction369.Cancel -> if(global==ObhodusPhase.Reconnecting)ObhodusPhase.Reconnecting else ObhodusPhase.Connecting
    else -> ObhodusPhase.Disconnected
}

internal enum class AdaptiveBlock369 { None, SystemManaged, RoomFull }
internal fun adaptiveBlock369(choice:AdaptiveChoice369,systemManaged:Boolean,roomFull:Boolean):AdaptiveBlock369=when {
    systemManaged -> AdaptiveBlock369.SystemManaged
    roomFull&&choice.route==AdaptiveRoute369.Lte&&choice.action==AdaptiveAction369.Start -> AdaptiveBlock369.RoomFull
    else -> AdaptiveBlock369.None
}

/** Stale connect intent is rejected, never silently redirected or turned into stop.
 * A displayed stop/cancel may stop an owned handoff but never start a fresh VPN. */
internal fun adaptiveTap369(shown:AdaptiveChoice369,fresh:AdaptiveChoice369):Boolean=when(shown.action){
    AdaptiveAction369.Start,AdaptiveAction369.Configure -> shown.route==fresh.route&&shown.action==fresh.action
    AdaptiveAction369.Stop,AdaptiveAction369.Cancel -> fresh.action==AdaptiveAction369.Stop||fresh.action==AdaptiveAction369.Cancel
    else -> false
}

/** Callback identity is independent of callback payload/order. A late event from
 * a former listening period cannot refresh a stopped or reopened surface. */
internal class ObserverEpoch369 {
    private var generation=0L
    var listening=false;private set
    fun open():Long { check(!listening);listening=true;return ++generation }
    fun close(){listening=false}
    fun isCurrent(token:Long)=listening&&generation==token
}
