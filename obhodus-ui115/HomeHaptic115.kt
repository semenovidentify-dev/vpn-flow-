package org.olcbox.app.ui.features.home
internal fun homeCtaHaptic115(action:AdaptiveAction369,setup:SetupTap376,enabled:Boolean):ObhodusPhase? =
    if(!enabled||setup!=SetupTap376.ExistingAction)null else when(action){
        AdaptiveAction369.Start->ObhodusPhase.Connecting
        AdaptiveAction369.Stop,AdaptiveAction369.Cancel->ObhodusPhase.Stopping
        else->null
    }
internal data class HapticPending115(val route:AdaptiveRoute369,val acceptedAtMs:Long,val sawPending:Boolean=false)
internal data class HapticResult115(val next:HapticPending115?,val confirm:Boolean=false)
internal fun observeHaptic115(p:HapticPending115?,phase:ObhodusPhase,proof:Boolean,visible:Boolean,route:AdaptiveRoute369?,nowMs:Long):HapticResult115{
    if(p==null||!visible||route!=p.route||nowMs<p.acceptedAtMs||nowMs-p.acceptedAtMs>45_000L)return HapticResult115(null)
    return when(phase){
        ObhodusPhase.Connected->if(proof)HapticResult115(null,nowMs-p.acceptedAtMs>=350L)else HapticResult115(null)
        ObhodusPhase.Connecting->HapticResult115(p.copy(sawPending=true))
        ObhodusPhase.Reconnecting,ObhodusPhase.Stopping,ObhodusPhase.Failed->HapticResult115(null)
        ObhodusPhase.Disconnected->HapticResult115(if(p.sawPending)null else p)
    }
}

internal fun statusReveal115(changed:Boolean,visible:Boolean)=changed&&visible
