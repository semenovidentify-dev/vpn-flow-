#!/usr/bin/env python3
"""Independent YouTube OFF while AWG stays connected; user-triggered restore
from forced-AWG fallback is allowed once, never a polling recovery."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
p=root/"vpn/service/OlcboxVpnService.kt"
s=p.read_text()
def edit(old,new):
 global s
 if s.count(old)!=1:raise SystemExit(f"unsafe independent YT anchor {s.count(old)}: {old[:120]}")
 s=s.replace(old,new,1)
edit('''        when(action){
            YoutubeOffAction366.StopService''','''        if(awgRequestedLab){
            // Turning a local optional mode off is not a request to stop AWG,
            // even when LTE-only automation is separately armed.
            if(awgOwnerLab&&OlcboxVpnState.status.value is VpnStatus.Connected){
                if(runtime!=null){
                    val ownerGeneration=generation
                    scope.launch{detachAwgYoutubeLab(ownerGeneration,runtime)}
                }
            }else if(baseline!=null && shouldRestartForStartCommand()){
                applyStartOptions(baseline)
                startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
            }
            return
        }
        when(action){
            YoutubeOffAction366.StopService''')
edit('''    private fun requestYoutubeUpdate():Boolean = requestYoutubeUpdate369(false)''','''    @Synchronized
    private fun requestYoutubeUpdate():Boolean {
        val network=currentNetwork
        if(awgRequestedLab&&awgOwnerLab&&youtubeRequested&&YoutubeExperimentPrefs353.enabled(this)&&
            YoutubeExperimentControl353.state.value.mode==YoutubeExperimentControl353.Mode.StandardRtc&&
            org.olcbox.app.vpn.service.engine.AwgControlLab.state.value==org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active&&
            network?.transportOrNull()==UpstreamTransport.Wifi&&
            youtubeRuntime?.physicalNetwork(network)?.validated==true&&
            youtubeUpdateJob?.isCompleted!=false&&startupJob?.isActive!=true){
            // One explicit retry, then normal one-shot verification budget.
            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Starting)
            youtubeBudget369.reset()
            addLog("Manual YouTube recovery requested on AWG fallback")
            startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
            return true
        }
        return requestYoutubeUpdate369(false)
    }

    private suspend fun detachAwgYoutubeLab(ownerGeneration:Long,runtime:YoutubeRuntime353){
        youtubeDisableStop366?.join()
        tunnelMutex.withLock{
            fun current()=ownerGeneration==generation&&awgRequestedLab&&awgOwnerLab&&
                runtime===youtubeRuntime&&!youtubeRequested&&!YoutubeExperimentPrefs353.enabled(this)
            if(!current())return@withLock
            if(!stopBridge()){
                if(current())startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
                return@withLock
            }
            runtime.stop()
            coroutineContext.ensureActive()
            if(!current())return@withLock
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeAppOnly=false
            if(TunnelSession.needsHandover(tunSpec,currentTunSpec())&&handOverInterface(ownerGeneration)!=null){
                if(ownerGeneration==generation)startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
                return@withLock
            }
            if(!ensureBridge()){
                if(ownerGeneration==generation)startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
                return@withLock
            }
            addLog("YouTube local mode disabled; AWG native session retained")
        }
    }''')
p.write_text(s)
q=root/"vpn/YoutubeExperimentControl353.kt"
s=q.read_text()
old="            return live.enabled && live.mode==Mode.LocalWifi &&"
assert s.count(old)==1
q.write_text(s.replace(old,'''            val awgFallback=live.mode==Mode.StandardRtc &&
                org.olcbox.app.vpn.service.engine.AwgControlLab.state.value==org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active
            return live.enabled && (live.mode==Mode.LocalWifi||awgFallback) &&''',1))
q=root/"ui/activities/AndroidMainScreen.kt"
s=q.read_text()
old="        val experiment by YoutubeExperimentControl353.state.collectAsStateWithLifecycle()"
assert s.count(old)==1
s=s.replace(old,old+'''
        val awgStateLab by org.olcbox.app.vpn.service.engine.AwgControlLab.state.collectAsStateWithLifecycle()
''',1)
old="canUpdateOnCurrentNetwork=!systemManaged && experiment.mode==YoutubeExperimentControl353.Mode.LocalWifi,"
assert s.count(old)==1
q.write_text(s.replace(old,'''canUpdateOnCurrentNetwork=!systemManaged && (experiment.mode==YoutubeExperimentControl353.Mode.LocalWifi ||
                    (experiment.mode==YoutubeExperimentControl353.Mode.StandardRtc&&
                    awgStateLab==org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active)),''',1))
print("AWG_YOUTUBE_INDEPENDENT_OFF_MANUAL_RESTORE_APPLIED")
