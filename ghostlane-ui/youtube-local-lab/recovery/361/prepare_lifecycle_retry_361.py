#!/usr/bin/env python3
"""Generation-owned stop and transport retry, narrowly against exact 359/360 service."""
from pathlib import Path
import sys, hashlib
root=Path(sys.argv[1])
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="ac7e4555c9ed70aa6922480d61dcf11607f32b91aa9395ccab27ab2495a1e2ea", "unexpected service baseline"
s=p.read_text()
def one(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b,1)
one('import kotlinx.coroutines.CoroutineScope','import kotlinx.coroutines.CoroutineStart\nimport kotlinx.coroutines.CoroutineScope')
one('    private var cleanupJob: Job? = null','    @Volatile private var cleanupJob: Job? = null\n    private val cleanupOwner361 = CleanupOwner361()')
one('''        isRestart: Boolean = false
    ) {
        // Old routed HEV''','''        isRestart: Boolean = false,
        preserveBackoff: Boolean = false,
    ) {
        // Old routed HEV''')
one('''        val abortBarrier = startupAbortGate.queue(hadPendingStartup) {''','''        val abortBarrier = startupAbortGate.queue(hadPendingStartup && cleanupJob?.isActive != true) {''')
one('''        if (!isMigration) {
            resetRecoveryState()
        }
        val requestedGeneration''','''        if (!isMigration && !preserveBackoff) {
            resetRecoveryState()
        }
        val requestedGeneration''')
one('''                    if(requestedGeneration==generation){
                        setStatus(VpnStatus.Reconnecting)
                        updateNotification("Waiting for previous transport...")
                        scheduleTransportRetry(requestedGeneration,"previous native stop pending")
                    }''','''                    coroutineContext.ensureActive()
                    waitAndRetry361(requestedGeneration, "Waiting for previous transport...",
                        "previous native stop pending", RetryStart361(isMigration, forceFullRestart, isRestart))''')
one('''                        if(requestedGeneration==generation){
                            setStatus(VpnStatus.Reconnecting)
                            updateNotification("Waiting for previous cleanup...")
                            scheduleTransportRetry(requestedGeneration,"previous cleanup pending")
                        }''','''                        coroutineContext.ensureActive()
                        waitAndRetry361(requestedGeneration, "Waiting for previous cleanup...",
                            "previous cleanup pending", RetryStart361(isMigration, forceFullRestart, isRestart))''')
one('''                if (!isMigration) {
                    registerNetworkMonitor()
                    updateUnderlyingNetwork(findActiveUpstreamNetwork())
                }''','''                coroutineContext.ensureActive()
                if (requestedGeneration != generation) return@launch
                if (!isMigration) {
                    synchronized(this@OlcboxVpnService) {
                        if (requestedGeneration != generation) return@launch
                        registerNetworkMonitor()
                    }
                    if (requestedGeneration != generation) return@launch
                    updateUnderlyingNetwork(findActiveUpstreamNetwork())
                }''')
one('''            } finally {
                if (requestedGeneration == generation) {
                    releaseWakeLock()
                    Log.i("VPNFlowTiming", "attempt_ms=${android.os.SystemClock.elapsedRealtime() - connectStartedAt}")
                }
            }''','''            } finally {
                synchronized(this@OlcboxVpnService) {
                    if (requestedGeneration == generation) {
                        releaseWakeLock()
                        Log.i("VPNFlowTiming", "attempt_ms=${android.os.SystemClock.elapsedRealtime() - connectStartedAt}")
                    }
                }
            }''')
one('''                if(!stopBridge())return true
                runtime.stop()''','''                if (!stopBridge()) {
                    coroutineContext.ensureActive()
                    waitAndRetry361(requestedGeneration, "Waiting for tunnel",
                        "previous tunnel bridge pending", RetryStart361(true, true, true))
                    return true
                }
                runtime.stop()''')
one('''        if(!stopBridge()){
            setStatus(VpnStatus.Reconnecting);updateNotification("Waiting for tunnel")
            return true
        }''','''        if (!stopBridge()) {
            coroutineContext.ensureActive()
            waitAndRetry361(requestedGeneration, "Waiting for tunnel",
                "previous tunnel bridge pending", RetryStart361(true, true, true))
            return true
        }''')
# The existing cleanup owns a stopped native process; a new explicit stop
# transfers ownership instead of creating a second native stop.
one('''    private fun cleanup(stopService: Boolean = true) {''','''    private fun cleanup(stopService: Boolean = true, stopStartId: Int? = null) {''')
one('''                addLog("Stop VPN requested")
                cleanup()''','''                addLog("Stop VPN requested")
                cleanup(stopStartId = startId)''')
one('''                    YoutubeExperimentControl353.mode(false,YoutubeExperimentControl353.Mode.Disabled)
                    cleanup()''','''                    YoutubeExperimentControl353.mode(false,YoutubeExperimentControl353.Mode.Disabled)
                    cleanup(stopStartId = startId)''')
one('''                addLog("Smart connection: parking on Wi-Fi")
                cleanup()''','''                addLog("Smart connection: parking on Wi-Fi")
                cleanup(stopStartId = startId)''')
one('''            if (stopService) stopSelf()
            return
        }
        if (status is VpnStatus.Stopping''','''            if (stopService) {
                if (stopStartId != null) stopSelfResult(stopStartId) else stopSelf()
            }
            return
        }
        if (status is VpnStatus.Stopping''')
one('''        if (cleanupJob?.isActive == true) return

        val status''','''        val reuseCleanup = cleanupJob?.isActive == true

        val status''')
one('''        if (status is VpnStatus.Disconnected &&
            startupJob?.isActive''','''        if (!reuseCleanup && status is VpnStatus.Disconnected &&
            startupJob?.isActive''')
one('''        if (status is VpnStatus.Stopping && cleanupJob?.isActive == true) return

        val cleanupGeneration = ++generation
        startedBySystem''','''        val cleanupGeneration = ++generation
        cleanupOwner361.claim(cleanupGeneration, stopService, stopStartId)
        startedBySystem''')
one('''        stopAuthenticatedSocksProxy()
        updateUnderlyingNetwork(null)
        unbindProcessFromNetwork()

        val abortBarrier = startupAbortGate.pending()
        cleanupJob = scope.launch {''','''        if (reuseCleanup) return
        stopAuthenticatedSocksProxy()
        updateUnderlyingNetwork(null)
        unbindProcessFromNetwork()

        val abortBarrier = startupAbortGate.pending()
        cleanupJob = scope.launch(start = CoroutineStart.LAZY) {''')
one('''                if (generation == cleanupGeneration) {
                    setStatus(VpnStatus.Disconnected)
                    addLog("${activeModeLabel()} stopped")
                }

                stopMobileAndWait()
                resetRecoveryState()''','''                synchronized(this@OlcboxVpnService) {
                    if (cleanupOwner361.owns(generation)) {
                        setStatus(VpnStatus.Disconnected)
                        addLog("${activeModeLabel()} stopped")
                    }
                }

                stopMobileAndWait()
                synchronized(this@OlcboxVpnService) {
                    if (cleanupOwner361.owns(generation)) resetRecoveryState()
                }''')
one('''                if (generation == cleanupGeneration) {
                    if (vpnInterface != null || tun2socksToStop) stopVisibleVpnProcesses()
                    if (OlcboxVpnState.status.value !is VpnStatus.Disconnected) setStatus(VpnStatus.Disconnected)
                }
            } finally {
                if (stopService && generation == cleanupGeneration) stopSelf()
            }
        }
    }''','''                val finishOwnedCleanup = synchronized(this@OlcboxVpnService) {
                    cleanupOwner361.owns(generation)
                }
                if (finishOwnedCleanup && (vpnInterface != null || tun2socksToStop)) stopVisibleVpnProcesses()
                synchronized(this@OlcboxVpnService) {
                    if (cleanupOwner361.owns(generation) && OlcboxVpnState.status.value !is VpnStatus.Disconnected)
                        setStatus(VpnStatus.Disconnected)
                }
            } finally {
                synchronized(this@OlcboxVpnService) {
                    // Native cleanup is finished before releasing the slot.
                    if (cleanupJob === coroutineContext[Job]) cleanupJob = null
                    if (cleanupOwner361.stops(generation)) {
                        val stopId = cleanupOwner361.stopId(generation)
                        if (stopId != null) stopSelfResult(stopId)
                        else if (startOptionsJob?.isActive != true) stopSelf()
                    }
                }
            }
        }
        cleanupJob?.start()
    }''')
# Existing scheduled recovery must not let a superseded timer clear another timer.
one('''    private fun requestTransportRecovery(''','''    @Synchronized
    private fun requestTransportRecovery(''')
one('''        recoveryJob = scope.launch {
            val ready = recoveryReady332(''','''        recoveryJob = scope.launch(start = CoroutineStart.LAZY) {
            val ready = recoveryReady332(''')
one('''            val currentStatus = OlcboxVpnState.status.value
            if (currentStatus !is VpnStatus.Connected && currentStatus !is VpnStatus.Reconnecting) {
                return@launch
            }

            recoveryRequestedForGeneration''','''            synchronized(this@OlcboxVpnService) {
            val currentStatus = OlcboxVpnState.status.value
            if (!retryOwns361(recoveryGeneration, generation, recoveryJob, coroutineContext[Job],
                    isActive, currentStatus is VpnStatus.Connected || currentStatus is VpnStatus.Reconnecting)) {
                return@synchronized
            }

            recoveryRequestedForGeneration''')
one('''            recoveryJob = null
            startTunnel(isMigration = true, forceFullRestart = fullRestart)
        }
    }

    private fun refreshWakeLock''','''            recoveryJob = null
            startTunnel(isMigration = true, forceFullRestart = fullRestart)
            }
        }
        recoveryJob?.start()
    }

    private fun refreshWakeLock''')
one('''    private fun scheduleTransportRetry(
        requestedGeneration: Long,
        reason: String,
        baseDelayMs: Long = RECONNECT_RETRY_BASE_DELAY_MS
    ) {
        val delayMs = nextReconnectRetryDelay(baseDelayMs)
        recoveryJob?.cancel()
        recoveryJob = scope.launch {
            addLog("Retrying transport after $reason in ${delayMs / 1_000}s")
            delay(delayMs)
            if (generation != requestedGeneration) return@launch
            if (OlcboxVpnState.status.value !is VpnStatus.Reconnecting) return@launch

            recoveryJob = null
            startTunnel(isMigration = true)
        }
    }''','''    @Synchronized
    private fun waitAndRetry361(
        requestedGeneration: Long, notification: String, reason: String,
        retry: RetryStart361 = RetryStart361(),
    ) {
        if (requestedGeneration != generation) return
        setStatus(VpnStatus.Reconnecting)
        updateNotification(notification)
        scheduleTransportRetry(requestedGeneration, reason, retry = retry)
    }

    @Synchronized
    private fun scheduleTransportRetry(
        requestedGeneration: Long,
        reason: String,
        baseDelayMs: Long = RECONNECT_RETRY_BASE_DELAY_MS,
        retry: RetryStart361 = RetryStart361(),
    ) {
        if (generation != requestedGeneration || OlcboxVpnState.status.value !is VpnStatus.Reconnecting) return
        val delayMs = nextReconnectRetryDelay(baseDelayMs)
        recoveryJob?.cancel()
        recoveryJob = scope.launch(start = CoroutineStart.LAZY) {
            addLog("Retrying transport after $reason in ${delayMs / 1_000}s")
            delay(delayMs)
            synchronized(this@OlcboxVpnService) {
                if (!retryOwns361(requestedGeneration, generation, recoveryJob, coroutineContext[Job],
                        isActive, OlcboxVpnState.status.value is VpnStatus.Reconnecting)) return@synchronized
                recoveryJob = null
                startTunnel(retry.migration, retry.fullRestart, retry.restart, preserveBackoff = true)
            }
        }
        recoveryJob?.start()
    }''')
helper=root/'sharedUI/src/jvmAndroidMain/kotlin/org/olcbox/app/vpn/service/LifecycleRetry361.kt'
assert not helper.exists()
helper.write_text('''package org.olcbox.app.vpn.service

/** Start intent survives a barrier timeout, including initial network registration. */
internal data class RetryStart361(val migration:Boolean=true, val fullRestart:Boolean=false, val restart:Boolean=false)

/** Caller serializes ownership changes and final commits on the service monitor. */
internal class CleanupOwner361 {
    private var generation=-1L
    private var stopService=false
    private var startId:Int?=null
    fun claim(g:Long,stop:Boolean,id:Int?=null) { generation=g; stopService=stop; startId=id }
    fun owns(g:Long)=generation==g
    fun stops(g:Long)=owns(g)&&stopService
    fun stopId(g:Long)=startId.takeIf { stops(g) }
}

/** A cancelled or replaced timer cannot erase or execute its replacement. */
internal fun retryOwns361(expected:Long,current:Long,scheduled:Any?,executing:Any?,active:Boolean,allowed:Boolean)=
    expected==current && scheduled!=null && scheduled===executing && active && allowed
''')
p.write_text(s)
print("OBHODUS_361_LIFECYCLE_SOURCE PASS")
test=root/'sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/service/LifecycleRetry361Test.kt'
assert not test.exists()
test.write_bytes(Path(__file__).with_name('LifecycleRetry361Test.kt').read_bytes())
