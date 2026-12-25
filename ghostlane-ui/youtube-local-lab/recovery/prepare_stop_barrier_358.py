#!/usr/bin/env python3
"""Move superseded native stop off main; serialize start/cleanup scheduling.
Do not start a later transport while an earlier native stop is still in flight.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
s=p.read_text()
def one(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b,1)
one('    private val tunnelMutex = Mutex()','''    private val tunnelMutex = Mutex()
    // Native stopOlc can take seconds; chain its aborts on IO instead of
    // blocking Android's main looper or allowing an old stop to hit a new run.
    private val startupAbortGate = org.olcbox.app.vpn.service.StartupAbortGate358(scope, Dispatchers.IO)''')
one('    private fun startTunnel(\n','    @Synchronized\n    private fun startTunnel(\n')
one('''        if (hadPendingStartup) {
            addLog("Canceling pending olcRTC start")
            stopMobile()
            stopTun2socks()
        }''','''        val abortBarrier = startupAbortGate.queue(hadPendingStartup) {
            addLog("Canceling pending olcRTC start")
            stopMobile()
            stopTun2socks()
        }''')
one('''        startupJob = scope.launch {
            try {
                cleanupJob?.takeIf { it.isActive }?.let {''','''        startupJob = scope.launch {
            try {
                if(!awaitStartupAbort358(abortBarrier, PREVIOUS_STOP_WAIT_MS)) {
                    if(requestedGeneration==generation){
                        setStatus(VpnStatus.Reconnecting)
                        updateNotification("Waiting for previous transport...")
                        scheduleTransportRetry(requestedGeneration,"previous native stop pending")
                    }
                    return@launch
                }
                coroutineContext.ensureActive()
                if(requestedGeneration!=generation)return@launch
                cleanupJob?.takeIf { it.isActive }?.let {''')
one('''                    if (!completed) {
                        addLog("Previous olcRTC cleanup is still pending; forcing transport cleanup")
                        it.cancel()
                        stopTransportProcesses(closeTun = true, waitForSocksPort = false)
                    }''','''                    if (!completed) {
                        // A blocking native call cannot be canceled safely by
                        // canceling its coroutine. Preserve the hold and retry
                        // rather than let that old stop race the next transport.
                        addLog("Previous olcRTC cleanup still pending; waiting before reconnect")
                        if(requestedGeneration==generation){
                            setStatus(VpnStatus.Reconnecting)
                            updateNotification("Waiting for previous cleanup...")
                            scheduleTransportRetry(requestedGeneration,"previous cleanup pending")
                        }
                        return@launch
                    }''')
one('    private fun cleanup(stopService: Boolean = true) {','    @Synchronized\n    private fun cleanup(stopService: Boolean = true) {')
one('''        cleanupJob = scope.launch {
            try {
                youtubeRuntime?.stop()''','''        val abortBarrier = startupAbortGate.pending()
        cleanupJob = scope.launch {
            try {
                // A later start waits for this cleanup; it cannot overtake the abort.
                abortBarrier?.join()
                youtubeRuntime?.stop()''')
# The early Disconnected fast path must not skip cleanup with pending native stop.
one('''            startupJob?.isActive != true &&
            youtubeRuntime == null &&''','''            startupJob?.isActive != true &&
            startupAbortGate.pending()?.isActive != true &&
            youtubeRuntime == null &&''')
p.write_text(s)
common=root/'sharedUI/src/jvmAndroidMain/kotlin/org/olcbox/app/vpn/service/StartupAbortGate358.kt'
test=root/'sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/service/StartupAbortGate358Test.kt'
common.parent.mkdir(parents=True,exist_ok=True)
test.parent.mkdir(parents=True,exist_ok=True)
assert not common.exists() and not test.exists()
common.write_text("""package org.olcbox.app.vpn.service

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/** Only enqueue an IO stop when an earlier start must be interrupted.
 * Canceling a waiter never cancels the real stop; later waiters share the barrier.
 */
internal class StartupAbortGate358(private val scope:CoroutineScope,private val io:CoroutineDispatcher) {
    private var tail:Job?=null
    @Synchronized fun queue(needed:Boolean,action:suspend ()->Unit):Job? {
        val prior=tail
        if(!needed)return prior
        val next=scope.launch(io){
            prior?.join()
            action()
        }
        tail=next
        return next
    }
    @Synchronized fun pending():Job?=tail
}

internal suspend fun awaitStartupAbort358(barrier:Job?, timeoutMs:Long):Boolean =
    if(barrier==null)true else withTimeoutOrNull(timeoutMs){barrier.join();true} ?: false
""")
test.write_text("""package org.olcbox.app.vpn.service

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import kotlin.test.assertNull

@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class StartupAbortGate358Test {
    @Test fun noSupersessionCreatesNoJob()=runTest {
        val gate=StartupAbortGate358(this,StandardTestDispatcher(testScheduler))
        assertNull(gate.queue(false){error("unexpected abort")})
        assertTrue(awaitStartupAbort358(gate.pending(),10))
    }
    @Test fun oldStopCannotOvertakeSecondStopOrNewStart()=runTest {
        val gate=StartupAbortGate358(this,StandardTestDispatcher(testScheduler))
        val log=mutableListOf<String>()
        val release=CompletableDeferred<Unit>()
        gate.queue(true){log.add("old-stop");release.await();log.add("old-ended")}
        val second=gate.queue(true){log.add("second-stop")}
        val waiter=launch{if(awaitStartupAbort358(second,1000))log.add("new-start")}
        runCurrent()
        assertEquals(listOf("old-stop"),log)
        release.complete(Unit)
        waiter.join()
        assertEquals(listOf("old-stop","old-ended","second-stop","new-start"),log)
    }
    @Test fun aTimedOutWaiterCannotCancelNativeStop()=runTest {
        val gate=StartupAbortGate358(this,StandardTestDispatcher(testScheduler))
        val release=CompletableDeferred<Unit>()
        val running=gate.queue(true){release.await()}!!
        assertFalse(awaitStartupAbort358(running,10))
        assertTrue(running.isActive)
        assertEquals(running,gate.queue(false){error("unexpected stop")})
        release.complete(Unit)
        assertTrue(awaitStartupAbort358(running,100))
    }
}
""")
print('OBHODUS_358_SERIALIZED_OFF_MAIN_STOP_SOURCE_PASS')
