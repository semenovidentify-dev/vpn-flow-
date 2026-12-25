#!/usr/bin/env python3
"""Do not discard current bridge exit during manual update or restore stale routes."""
from pathlib import Path
import sys,hashlib
base=Path(sys.argv[1])/'sharedUI/src'
def checked(path,sha):
 p=base/path
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,(p,'unexpected baseline')
 return p,p.read_text()
def one(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt','4d4f011043e47d85448c980154dc66f925b12d01b8b6f4642db88b03ee87f3cd')
s=one(s,'''    private fun requestYoutubeUpdate(){
        if(youtubeUpdateJob?.isActive==true)return''','''    @Synchronized
    private fun requestYoutubeUpdate(){
        // Cancellation is not completion: a manual restore may still be
        // inside its NonCancellable finally. Don't overlap its job or signal.
        if(youtubeUpdateJob?.isCompleted==false)return''')
s=one(s,'''        fun current():Boolean = youtubeRequested && runtime===youtubeRuntime &&
            network==currentNetwork && runtime.physicalNetwork(network)==initial.network
        youtubeUpdateJob=scope.launch {''','''        val requestedGeneration364=generation
        fun owns():Boolean = manualYoutubeUpdateOwned364(requestedGeneration364,generation,
            youtubeRequested,runtime===youtubeRuntime,network==currentNetwork,
            cancelled=youtubeUpdateJob?.isCancelled==true)
        fun current():Boolean = owns() && runtime.physicalNetwork(network)==initial.network
        youtubeUpdateJob=scope.launch(start=CoroutineStart.LAZY) {''')
s=one(s,'''                    phase={ phase,date -> YoutubeExperimentControl353.update(phase,date) },
                    trial={ program,limit ->
                        val at=android.os.SystemClock.elapsedRealtime()
                        val signal=CompletableDeferred<Long>()
                        youtubeMediaSignal=signal''','''                    phase={ phase,date -> synchronized(this@OlcboxVpnService) {
                        if(owns()) YoutubeExperimentControl353.update(phase,date)
                    } },
                    trial=trial@{ program,limit ->
                        if(!current())return@trial ManualTrialObservation353(TypedDpiProbeResult.Indeterminate,0)
                        val at=android.os.SystemClock.elapsedRealtime()
                        val signal=CompletableDeferred<Long>()
                        synchronized(this@OlcboxVpnService) {
                            if(!owns())return@trial ManualTrialObservation353(TypedDpiProbeResult.Indeterminate,0)
                            youtubeMediaSignal=signal
                        }''')
s=one(s,'switchYoutubeProgram(runtime,network,program,true)','switchYoutubeProgram(runtime,network,program,true,::owns,::current)')
s=one(s,'''                        youtubeMediaSignal=null
                        ManualTrialObservation353''','''                        if(youtubeMediaSignal===signal)youtubeMediaSignal=null
                        ManualTrialObservation353''')
s=one(s,'''                        val restored=switchYoutubeProgram(runtime,network,program,false)
                        if(!restored && current()){
                            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                            youtubeTicket?.let{runtime.transitions.localFailure(it)}
                            scope.launch {startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)}
                        }''','''                        val restored=switchYoutubeProgram(runtime,network,program,false,::owns,::current)
                        if(!restored && current()) synchronized(this@OlcboxVpnService) {
                            if(owns()){
                                YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                                youtubeTicket?.let{runtime.transitions.localFailure(it)}
                                scope.launch {
                                    synchronized(this@OlcboxVpnService) {
                                        if(owns())startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                                    }
                                }
                            }
                        }''')
s=one(s,'''            } finally {youtubeMediaSignal=null}
        }
    }

    private suspend fun switchYoutubeProgram(runtime:YoutubeRuntime353,network:Network,
        program:TypedDpiProgram,probe:Boolean):Boolean=tunnelMutex.withLock{
        if(!youtubeRequested || runtime!==youtubeRuntime || currentNetwork!=network)return@withLock false''','''            } finally {youtubeMediaSignal=null}
        }
        // Publish the lazy job before it can finish or an exit can observe it.
        youtubeUpdateJob?.start()
    }

    private suspend fun switchYoutubeProgram(runtime:YoutubeRuntime353,network:Network,
        program:TypedDpiProgram,probe:Boolean,owns:()->Boolean,current:()->Boolean):Boolean=tunnelMutex.withLock{
        if(!current() || !youtubeRequested || runtime!==youtubeRuntime || currentNetwork!=network)return@withLock false''')
s=one(s,'''        if(!probe && old.localReady && !old.pending && runtime.activeProgram==program)return@withLock true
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
        true''','''        if(!probe && old.localReady && !old.pending && runtime.activeProgram==program &&
            tun2socksThread?.isAlive==true)return@withLock current()
        synchronized(this@OlcboxVpnService) {
            if(!owns())return@withLock false
            runtime.transitions.fence()
        }
        if(!stopBridge())return@withLock false
        coroutineContext.ensureActive()
        if(!current())return@withLock false
        runtime.stop()
        coroutineContext.ensureActive()
        if(!current() || currentNetwork!=network || runtime.physicalNetwork(network)!=physical)return@withLock false
        val ticket=synchronized(this@OlcboxVpnService) {
            if(!owns())return@withLock false
            runtime.transitions.begin(physical,old.youtubeUid,old.rtcRequested,old.rtcAllowed,
                old.systemAlwaysOn,old.lockdown,old.foreignOwner,manualRetry=true).also{youtubeTicket=it}
        }
        if(!runtime.startLocal(ticket,network,program,probe) || !current())return@withLock false
        val rtc=old.rtcAllowed && activeCorePort==null && socksUsername.startsWith("obd-ytrtc-v1-") && isActiveTransportRunning()
        synchronized(this@OlcboxVpnService) {
            if(!owns() || !runtime.transitions.ready(ticket,youtubeAppOnly,true,rtc))return@withLock false
        }
        if(!current())return@withLock false
        val pfd=vpnInterface?:return@withLock false
        if(!startTun2socks(pfd,reportError=false)){
            if(owns()) {
                synchronized(this@OlcboxVpnService) {
                    if(owns())runtime.transitions.localFailure(ticket)
                }
                // A new startup cannot take this mutex until the old local run
                // has stopped; no stale route may become active.
                runtime.stop()
            }
            return@withLock false
        }
        current()''')
# Defer the existing exit, don't drop it merely because a manual update owns transition.
old='''                        tunnelMutex.withLock {
                            synchronized(this@OlcboxVpnService) {
                                val state363 = runtime.transitions.read()
                                val status363 = OlcboxVpnState.status.value
                                if (localYoutubeBridgeRecovery363(
                                        generationCurrent = generation == bridgeGeneration363,
                                        localCurrent = youtubeRequested && youtubeLocalOnly && youtubeRuntime === runtime,
                                        ticketCurrent = youtubeTicket == ticket && state363.generation == ticket.generation &&
                                            !state363.pending && state363.localReady,
                                        intentionallyStopped = tun2socksStopRequested.get(),
                                        updating = youtubeUpdateJob?.isActive == true,
                                        activeStatus = status363 is VpnStatus.Connected || status363 is VpnStatus.Reconnecting
                                    )) {
                                    runtime.transitions.fence()
                                    YoutubeExperimentControl353.mode(true, YoutubeExperimentControl353.Mode.Held)
                                    addLog("YouTube local bridge exited; scheduling recovery")
                                    waitAndRetry361(bridgeGeneration363, "Waiting for tunnel",
                                        "local YouTube bridge exited", RetryStart361(true, true, true))
                                }
                            }
                        }'''
new='''                        awaitYoutubeBridgeUpdate364 {
                            tunnelMutex.withLock {
                                synchronized(this@OlcboxVpnService) {
                                    val state363 = runtime.transitions.read()
                                    val status363 = OlcboxVpnState.status.value
                                    // First revalidate exact bridge ownership without
                                    // treating an in-progress update as a lost event.
                                    if (!localYoutubeBridgeRecovery363(
                                            generationCurrent = generation == bridgeGeneration363,
                                            localCurrent = youtubeRequested && youtubeLocalOnly && youtubeRuntime === runtime,
                                            ticketCurrent = youtubeTicket == ticket && state363.generation == ticket.generation &&
                                                !state363.pending && state363.localReady,
                                            intentionallyStopped = tun2socksStopRequested.get(),
                                            updating = false,
                                            activeStatus = status363 is VpnStatus.Connected || status363 is VpnStatus.Reconnecting
                                        )) return@synchronized null
                                    val pending = youtubeUpdateJob?.takeIf { !it.isCompleted }
                                    if (pending != null) return@synchronized pending
                                    runtime.transitions.fence()
                                    YoutubeExperimentControl353.mode(true, YoutubeExperimentControl353.Mode.Held)
                                    addLog("YouTube local bridge exited; scheduling recovery")
                                    waitAndRetry361(bridgeGeneration363, "Waiting for tunnel",
                                        "local YouTube bridge exited", RetryStart361(true, true, true))
                                    null
                                }
                            }
                        }'''
s=one(s,old,new)
# Treat a cancelled job which is still restoring as owned by updater.
s=one(s,'youtubeUpdateJob?.isActive!=true)','youtubeUpdateJob?.isCompleted!=false)')
# Cancellation must resolve the visible busy phase even if old callbacks are fenced.
assert s.count('youtubeUpdateJob?.cancel()')==6
s=s.replace('youtubeUpdateJob?.cancel()','cancelYoutubeUpdate364()')
s=one(s,'''    @Synchronized
    private fun requestYoutubeUpdate(){''','''    @Synchronized
    private fun cancelYoutubeUpdate364(){
        val job=youtubeUpdateJob?:return
        if(!job.isCompleted) {
            job.cancel()
            YoutubeExperimentControl353.cancelPendingUpdate364()
        }
    }

    @Synchronized
    private fun requestYoutubeUpdate(){''')
p.write_text(s)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/YoutubeExperimentControl353.kt','0e5b28125c3d6b6fc62ccab3ef3103a58cc0bf201fbeeb5e16906188ee46028d')
s=one(s,'''    @Synchronized fun appliedDate(date:Long?){''','''    @Synchronized fun cancelPendingUpdate364(){
        val old=current.value
        if(old.update==ManualUpdatePhase353.Fetching || old.update==ManualUpdatePhase353.Testing)
            current.value=old.copy(update=ManualUpdatePhase353.CancelledRetained)
    }
    @Synchronized fun appliedDate(date:Long?){''')
p.write_text(s)
p,s=checked('commonMain/kotlin/org/olcbox/app/vpn/service/LocalYoutubeBridgeRecovery363.kt','99749c4e8479f06a0ed20e96b5dc9e909e931b9b5490f97e4299fa5ca0df0fa3')
s+='''

internal fun manualYoutubeUpdateOwned364(expected:Long,current:Long,requested:Boolean,
    sameRuntime:Boolean,sameNetwork:Boolean,cancelled:Boolean=false):Boolean =
    expected==current && requested && sameRuntime && sameNetwork && !cancelled

/** The evaluation returns a still-owned update to join, or null once the
 * event is retired/recovered. Join OUTSIDE evaluation's service/tunnel locks.
 * No polling: a wake only after the actual operation completes. */
internal suspend fun awaitYoutubeBridgeUpdate364(evaluate:suspend ()->kotlinx.coroutines.Job?) {
    while(true) {
        val pending=evaluate()?:return
        pending.join()
    }
}
'''
p.write_text(s)
p=base/'jvmTest/kotlin/org/olcbox/app/vpn/service/YoutubeUpdateOwnership364Test.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.runCurrent
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse

@OptIn(ExperimentalCoroutinesApi::class)
class YoutubeUpdateOwnership364Test {
    @Test fun currentDeadBridgeRecoversAfterWinnerPersistence() = runTest {
        for (replacement in listOf(false,true)) {
            val mutex=Mutex()
            val persistence=CompletableDeferred<Unit>()
            var ticket=1
            var recovered=0
            val update=launch { persistence.await() }
            val exit=launch {
                awaitYoutubeBridgeUpdate364 {
                    mutex.withLock {
                        if(!localYoutubeBridgeRecovery363(true,true,ticket==1,false,false,true))null
                        else if(!update.isCompleted)update
                        else { recovered++;null }
                    }
                }
            }
            runCurrent()
            assertEquals(0,recovered)
            // This must acquire the mutex while the exit waits for update.
            mutex.withLock { if(replacement)ticket=2 }
            persistence.complete(Unit)
            exit.join()
            assertEquals(if(replacement)0 else 1,recovered)
        }
    }
    @Test fun cancelledRestoreCannotOwnNewGenerationOnSameWifi() = runTest {
        for (replace in listOf(false,true)) {
            val entered=CompletableDeferred<Unit>()
            val release=CompletableDeferred<Unit>()
            var generation=7L
            val captured=generation
            var restored=0
            val old=launch {
                try { entered.complete(Unit); awaitCancellation() }
                finally { withContext(NonCancellable) {
                    release.await()
                    if(manualYoutubeUpdateOwned364(captured,generation,true,true,true,cancelled=true))restored++
                } }
            }
            entered.await()
            old.cancel()
            runCurrent()
            assertFalse(old.isCompleted)
            if(replace)generation++
            release.complete(Unit)
            old.join()
            assertEquals(0,restored)
            assertEquals(!replace,manualYoutubeUpdateOwned364(captured,generation,true,true,true,cancelled=false))
        }
    }
}
''')
print("OBHODUS_364_YOUTUBE_UPDATE_OWNERSHIP_SOURCE PASS")
