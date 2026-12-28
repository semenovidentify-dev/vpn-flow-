package org.olcbox.app.vpn.service.engine

import android.content.Context
import android.content.Intent
import org.olcbox.app.vpn.VpnStatus
import org.olcbox.app.vpn.service.OlcboxVpnActions
import org.olcbox.app.vpn.service.OlcboxVpnState
import org.olcbox.app.ui.features.home.*

internal object AdaptiveRouteControl369 {
    // Reservation is only a compare-and-set, not a queued action or timer.
    private val sequence=java.util.concurrent.atomic.AtomicLong()
    private val pending=java.util.concurrent.atomic.AtomicLong()
    fun release(token:Long){if(token!=0L)pending.compareAndSet(token,0L)}
    private fun phase(s:AwgControlLab.State)=when(s){
        AwgControlLab.State.Active->ObhodusPhase.Connected
        AwgControlLab.State.Starting->ObhodusPhase.Connecting
        AwgControlLab.State.Held->ObhodusPhase.Failed
        else->ObhodusPhase.Disconnected
    }
    fun globalPhase(status:VpnStatus)=when(status){
        VpnStatus.Connected->ObhodusPhase.Connected
        VpnStatus.Connecting->ObhodusPhase.Connecting
        VpnStatus.Reconnecting->ObhodusPhase.Reconnecting
        VpnStatus.Stopping->ObhodusPhase.Stopping
        is VpnStatus.Error->ObhodusPhase.Failed
        VpnStatus.Disconnected->ObhodusPhase.Disconnected
    }
    fun snapshot(context:Context):AdaptiveChoice369 {
        // Main-thread callers: state publishers and service commands are also main.
        val physical=AwgControlLab.effectivePhysicalNetwork369(context)
        return adaptiveChoice369(phase(AwgControlLab.state.value),phase(AwgControlLab.rtcState.value),globalPhase(OlcboxVpnState.status.value),
            when(physical){true->AdaptiveRoute369.Wifi;false->AdaptiveRoute369.Lte;null->null},true,true)
    }
    fun systemManaged()=OlcboxVpnState.systemVpnMode.value?.let{it.alwaysOn||it.lockdown}==true
    fun canStart(context:Context,wifi:Boolean):Boolean {
        if(systemManaged())return false
        val now=snapshot(context)
        return now.action==AdaptiveAction369.Start&&now.route==(if(wifi)AdaptiveRoute369.Wifi else AdaptiveRoute369.Lte)
    }
    fun start(context:Context,wifi:Boolean):Boolean {
        if(!canStart(context,wifi))return false
        val token=sequence.incrementAndGet()
        if(!pending.compareAndSet(0L,token))return false
        val ok=AwgControlLab.request(context,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE,adaptiveToken=token)
        if(!ok)release(token)
        return ok
    }
    fun stop(context:Context):Boolean {
        if(systemManaged())return false
        val now=snapshot(context)
        if(now.action!=AdaptiveAction369.Stop&&now.action!=AdaptiveAction369.Cancel)return false
        return runCatching {context.startService(Intent().apply{
            setClassName(context.packageName,OlcboxVpnActions.SERVICE_CLASS_NAME)
            action=OlcboxVpnActions.ACTION_STOP_VPN
        });true}.getOrDefault(false)
    }
}
