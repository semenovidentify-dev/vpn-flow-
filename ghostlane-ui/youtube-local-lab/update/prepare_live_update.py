#!/usr/bin/env python3
"""Overlay on reviewed stage4-integrated Android service. Experimental opt-in only."""
import sys
from pathlib import Path
def apply(p):
    s=p.read_text()
    def one(a,b):
        nonlocal s
        assert s.count(a)==1,(a[:100],s.count(a))
        s=s.replace(a,b,1)
    one('import org.olcbox.app.vpn.DpiPhysical','''import org.olcbox.app.vpn.DpiPhysical
import org.olcbox.app.vpn.YoutubeExperimentControl353
import org.olcbox.app.vpn.YoutubeManualUpdate353
import org.olcbox.app.vpn.TypedDpiProgram
import org.olcbox.app.vpn.TypedDpiProbeResult
import org.olcbox.app.vpn.ManualTrialObservation353
import kotlinx.coroutines.CompletableDeferred''')
    one('    @Volatile private var youtubeLocalOnly = false','''    @Volatile private var youtubeLocalOnly = false
    @Volatile private var youtubeAppOnly = false
    @Volatile private var youtubeOnlyRequested = false
    @Volatile private var youtubeUpdateJob: Job? = null
    @Volatile private var youtubeMediaSignal: CompletableDeferred<Long>? = null''')
    one('            youtubeRuntime?.let { runtime ->\n                runtime.revoke(network)','''            youtubeUpdateJob?.cancel()
            youtubeRuntime?.let { runtime ->
                runtime.revoke(network)''')
    one('                experimental.transitions.fence()\n                updateUnderlyingNetwork(upstream)','''                youtubeUpdateJob?.cancel()
                experimental.transitions.fence()
                updateUnderlyingNetwork(upstream)''')
    one('        when (startIntent.action) {\n            SmartConnectionControl334.ACTION_PARK -> {','''        when (startIntent.action) {
            YoutubeExperimentControl353.UPDATE -> {
                if(youtubeRuntime!=null && youtubeRequested)requestYoutubeUpdate()
                else if(!shouldRestartForStartCommand())stopSelf(startId)
                return START_NOT_STICKY
            }
            YoutubeExperimentControl353.DISABLE -> {
                youtubeUpdateJob?.cancel()
                if(youtubeOnlyRequested || (SmartConnectionControl334.enabled.value &&
                    currentNetworkTransport==UpstreamTransport.Wifi)){
                    youtubeRequested=false;youtubeOnlyRequested=false
                    YoutubeExperimentControl353.mode(false,YoutubeExperimentControl353.Mode.Disabled)
                    cleanup()
                    return START_NOT_STICKY
                }
                youtubeOnlyRequested=false
            }
            YoutubeExperimentControl353.ENABLE_ONLY -> {
                youtubeOnlyRequested=true
            }
            SmartConnectionControl334.ACTION_PARK -> {''')
    one('            OlcboxVpnActions.ACTION_START_VPN -> {\n                if (startIntent','''            OlcboxVpnActions.ACTION_START_VPN -> {
                if(!shouldRestartForStartCommand())youtubeOnlyRequested=false
                if (startIntent''')
    one('        youtubeRuntime?.transitions?.fence()\n        val previousStartupJob','''        youtubeUpdateJob?.cancel()
        youtubeRuntime?.transitions?.fence()
        val previousStartupJob''')
    one('        if(!youtubeRequested || !SmartConnectionControl334.enabled.value ||','        if(!youtubeRequested || (!SmartConnectionControl334.enabled.value && !youtubeOnlyRequested) ||')
    one('        if(!youtubeRequested){\n            if(runtime!=null){','''        if(!youtubeRequested){
            if(runtime!=null){
                YoutubeExperimentControl353.mode(false,YoutubeExperimentControl353.Mode.Disabled)
                YoutubeExperimentControl353.revokeActive=null''')
    one('            runtime=YoutubeRuntime353(this){ _ ->','''            runtime=YoutubeRuntime353(this,onUnexpectedExit={ _ ->''')
    one('''                    startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                }
            }
            youtubeRuntime=runtime''','''                    YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                    val failed=r.activeProgram
                    val current=currentNetwork
                    if(failed!=null && current!=null && youtubeUpdateJob?.isActive!=true)
                        scope.launch(Dispatchers.IO){
                            YoutubeManualUpdate353(this@OlcboxVpnService).confirmedFailure(current,failed)
                        }
                    startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                }
            },onMediaTransport={ token,bytes ->
                val ep=youtubeTicket?.let{youtubeRuntime?.endpoint(it)}
                if(ep?.generation==token)youtubeMediaSignal?.complete(bytes)
            })
            youtubeRuntime=runtime
            YoutubeExperimentControl353.revokeActive={
                youtubeUpdateJob?.cancel()
                youtubeRuntime?.transitions?.fence()
            }''')
    one('            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeRequested=false\n            return false\n        }\n        val upstream=currentNetwork','''            YoutubeExperimentControl353.revokeActive=null
            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Unavailable)
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeAppOnly=false;youtubeRequested=false
            return false
        }
        val upstream=currentNetwork''')
    one('            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeRequested=false\n            return false\n        }\n        youtubeLocalOnly=','''            YoutubeExperimentControl353.revokeActive=null
            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Unavailable)
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeAppOnly=false;youtubeRequested=false
            return false
        }
        youtubeLocalOnly=''')
    one('        if(!stopBridge()){\n            setStatus(VpnStatus.Reconnecting);updateNotification("Waiting for tunnel")','''        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Starting)
        if(!stopBridge()){
            setStatus(VpnStatus.Reconnecting);updateNotification("Waiting for tunnel")''')
    # User opted into YouTube alone: on LTE preserve app-only capture, but use RTC;
    # Smart mode still uses the original full LTE split configuration.
    one('''        youtubeLocalOnly=SmartConnectionControl334.enabled.value && physical.kind==DpiPhysical.Wifi
        val ticket=runtime.transitions.begin(physical,uid,!youtubeLocalOnly,!youtubeLocalOnly,false,false,false)''','''        youtubeLocalOnly=(SmartConnectionControl334.enabled.value || youtubeOnlyRequested) && physical.kind==DpiPhysical.Wifi
        youtubeAppOnly=youtubeLocalOnly || (youtubeOnlyRequested && !SmartConnectionControl334.enabled.value)
        val ticket=runtime.transitions.begin(physical,uid,!youtubeLocalOnly,!youtubeLocalOnly,false,false,false)''')
    # on Wi-Fi loss fallback preserved, use a previously proven typed profile only
    # (disk read occurs once, only when enabling local mode).
    one('''            if(upstream==null || !runtime.startLocal(ticket,upstream)){
                runtime.transitions.localFailure(ticket)
            }''','''            val program=if(upstream!=null)withContext(Dispatchers.IO){
                val candidate=YoutubeManualUpdate353(this@OlcboxVpnService).lastWorkingCandidate(upstream)
                YoutubeExperimentControl353.appliedDate(candidate?.verifiedEpochSeconds?.times(1000L))
                candidate?.program ?: TypedDpiProgram.builtIn()
            }else TypedDpiProgram.builtIn()
            if(upstream==null || !runtime.startLocal(ticket,upstream,program)){
                runtime.transitions.localFailure(ticket)
            }''')
    one('            updateNotification("YouTube: local Wi-Fi")\n            return true','''            updateNotification("YouTube: local Wi-Fi")
            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.LocalWifi)
            return true''')
    one('        return runtime.transitions.ready(ticket,false,runtime.endpoint(ticket)!=null,\n            eligible && activeCorePort==null)','''        val local=runtime.endpoint(ticket)!=null
        val admitted=runtime.transitions.ready(ticket,youtubeAppOnly,local,eligible && activeCorePort==null)
        if(admitted)YoutubeExperimentControl353.mode(true,if(local)YoutubeExperimentControl353.Mode.LocalWifi else if(eligible && activeCorePort==null)YoutubeExperimentControl353.Mode.StandardRtc else YoutubeExperimentControl353.Mode.Held)
        return admitted''')
    one('    private inline fun <T> phaseTime(phase: String, block: () -> T): T {','''    private fun requestYoutubeUpdate(){
        if(youtubeUpdateJob?.isActive==true)return
        val runtime=youtubeRuntime?:return
        val network=currentNetwork?:return
        val initial=runtime.transitions.read()
        if(!initial.localReady || initial.pending || initial.network.kind!=DpiPhysical.Wifi || !initial.network.validated)return
        val prior=runtime.activeProgram?:TypedDpiProgram.builtIn()
        val operation=android.os.SystemClock.elapsedRealtime().coerceAtLeast(1)
        fun current():Boolean = youtubeRequested && runtime===youtubeRuntime &&
            network==currentNetwork && runtime.physicalNetwork(network)==initial.network
        youtubeUpdateJob=scope.launch {
            try{
                YoutubeManualUpdate353(this@OlcboxVpnService).update(network,operation,::current,prior,
                    phase={ phase,date -> YoutubeExperimentControl353.update(phase,date) },
                    trial={ program,limit ->
                        val at=android.os.SystemClock.elapsedRealtime()
                        val signal=CompletableDeferred<Long>()
                        youtubeMediaSignal=signal
                        // No polling. Reconfiguration and one native media-data
                        // threshold event share the explicit bounded deadline.
                        val outcome=withTimeoutOrNull(limit){
                            if(!switchYoutubeProgram(runtime,network,program,true)) {
                                if(current())TypedDpiProbeResult.ConfirmedLocalFailure else TypedDpiProbeResult.Indeterminate
                            }else{
                                signal.await()
                                // Actual bound Googlevideo data from the official
                                // app is a transport result, not a claim about ads
                                // or the rendered video; physical testing remains.
                                TypedDpiProbeResult.VerifiedBoundPlayback
                            }
                        }?:TypedDpiProbeResult.Indeterminate
                        youtubeMediaSignal=null
                        ManualTrialObservation353(outcome,android.os.SystemClock.elapsedRealtime()-at)
                    },
                    restore={ program ->
                        val restored=switchYoutubeProgram(runtime,network,program,false)
                        if(!restored && current()){
                            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                            youtubeTicket?.let{runtime.transitions.localFailure(it)}
                            scope.launch {startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)}
                        }
                        restored
                    })
            } finally {youtubeMediaSignal=null}
        }
    }

    private suspend fun switchYoutubeProgram(runtime:YoutubeRuntime353,network:Network,
        program:TypedDpiProgram,probe:Boolean):Boolean=tunnelMutex.withLock{
        if(!youtubeRequested || runtime!==youtubeRuntime || currentNetwork!=network)return@withLock false
        val physical=runtime.physicalNetwork(network)
        if(physical.kind!=DpiPhysical.Wifi || !physical.validated)return@withLock false
        val old=runtime.transitions.read()
        if(!probe && old.localReady && !old.pending && runtime.activeProgram==program)return@withLock true
        runtime.transitions.fence()
        if(!stopBridge())return@withLock false
        runtime.stop()
        coroutineContext.ensureActive()
        if(currentNetwork!=network || runtime.physicalNetwork(network)!=physical)return@withLock false
        val ticket=runtime.transitions.begin(physical,old.youtubeUid,old.rtcRequested,old.rtcAllowed,
            old.systemAlwaysOn,old.lockdown,old.foreignOwner,manualRetry=true)
        youtubeTicket=ticket
        if(!runtime.startLocal(ticket,network,program,probe))return@withLock false
        val rtc=old.rtcAllowed && activeCorePort==null && socksUsername.startsWith("obd-ytrtc-v1-") && isActiveTransportRunning()
        if(!runtime.transitions.ready(ticket,youtubeAppOnly,true,rtc))return@withLock false
        val pfd=vpnInterface?:return@withLock false
        if(!startTun2socks(pfd,reportError=false)){
            runtime.transitions.localFailure(ticket);runtime.stop()
            return@withLock false
        }
        true
    }

    private inline fun <T> phaseTime(phase: String, block: () -> T): T {''')
    one('                    youtubeLocalOnly,force) else null','                    youtubeAppOnly,force) else null')
    one('        if(youtubeLocalOnly)\n            return TunSpec(AndroidSplitTunnelMode.ProxySelected.value,setOf(yt),emptySet())','        if(youtubeAppOnly)\n            return TunSpec(AndroidSplitTunnelMode.ProxySelected.value,setOf(yt),emptySet())')
    one('    private fun cleanup(stopService: Boolean = true) {\n        youtubeRuntime?.transitions?.fence()','''    private fun cleanup(stopService: Boolean = true) {
        youtubeUpdateJob?.cancel()
        youtubeMediaSignal?.cancel()
        youtubeRuntime?.transitions?.fence()''')
    one('                youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false\n                stopVisibleVpnProcesses()','''                if(youtubeRuntime!=null)YoutubeExperimentControl353.mode(YoutubeExperimentPrefs353.enabled(this@OlcboxVpnService),
                    YoutubeExperimentControl353.Mode.Held)
                YoutubeExperimentControl353.revokeActive=null
                youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeAppOnly=false
                stopVisibleVpnProcesses()''')
    p.write_text(s)
    print("MANUAL STRATEGY UPDATE SERVICE OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
