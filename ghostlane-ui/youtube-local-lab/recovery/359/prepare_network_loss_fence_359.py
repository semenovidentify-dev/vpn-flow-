#!/usr/bin/env python3
"""Fence delayed loss and stale capability snapshots by selected handle/generation."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src'
p=root/'androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
once('    @Volatile private var networkLossJob: Job? = null','''    private val networkLossFence = NetworkLossFence359<Network, Job>()
    private val networkLossJob: Job? get() = networkLossFence.job(generation)''')
once('''        override fun onLost(network: Network) {
            addLog''','''        override fun onLost(network: Network) {
            val lossGeneration = generation
            addLog''')
once('''            networkLossJob?.cancel()
            val lossGeneration = generation
            networkLossJob = scope.launch {''','''            if (generation != lossGeneration || network != currentNetwork) return
            val loss = NetworkLossFence359.Loss(network, lossGeneration)
            val lossJob = scope.launch(start = kotlinx.coroutines.CoroutineStart.LAZY) {''')
a='if (!isActive || generation != lossGeneration || network != currentNetwork) return@launch'
assert s.count(a)==2
s=s.replace(a,'if (!isActive || generation != lossGeneration || network != currentNetwork || !networkLossFence.owns(loss)) return@launch')
once('''                    applySelectedUpstream(upstream, "Fallback")''','''                    if (!networkLossFence.resolve(lossGeneration, loss).accepted ||
                        generation != lossGeneration || network != currentNetwork ||
                        networkLossFence.snapshot(lossGeneration) != null) return@launch
                    applySelectedUpstream(upstream, "Fallback")''')
once('''                    addLog("Waiting for upstream network")
                }
            }
        }

        override fun onCapabilitiesChanged''','''                    addLog("Waiting for upstream network")
                }
            }
            val installed = networkLossFence.install(loss, lossJob)
            if (!installed.accepted) {
                lossJob.cancel()
                return
            }
            installed.previous?.cancel()
            lossJob.start()
        }

        override fun onCapabilitiesChanged''')
once('''        private fun handleNetworkChange(network: Network, reason: String) {
            val caps''','''        private fun handleNetworkChange(network: Network, reason: String) {
            val eventGeneration = generation
            val loss = networkLossFence.snapshot(eventGeneration)
            if (reason == "Available") networkLossFence.noteAvailable(eventGeneration, loss, network)
            val caps''')
once('''            val upstream = findActiveUpstreamNetwork() ?: return
            networkLossJob?.cancel()
            applySelectedUpstream(upstream, reason)''','''            // Android may report Available before usable capabilities; keep
            // this token's genuine reappearance until its subsequent callback.
            val excluded = loss?.network?.takeUnless {
                networkLossFence.canSelectReturned(eventGeneration, loss, network)
            }
            val upstream = findActiveUpstreamNetwork(excluded) ?: return
            if (generation != eventGeneration) return
            val resolved = networkLossFence.resolve(eventGeneration, loss)
            if (!resolved.accepted) return
            resolved.previous?.cancel()
            if (generation != eventGeneration || networkLossFence.snapshot(eventGeneration) != null) return
            val restored = loss != null && upstream == loss.network
            applySelectedUpstream(upstream, if (restored) "Restored" else reason)''')
once('''        watchdogJob?.cancel()
        networkLossJob?.cancel()
        recoveryJob?.cancel()
        recoveryJob = null
        val abortBarrier''','''        watchdogJob?.cancel()
        recoveryJob?.cancel()
        recoveryJob = null
        val abortBarrier''')
once('''        val requestedGeneration = ++generation
        val connectStartedAt''','''        val requestedGeneration = ++generation
        networkLossFence.advance(requestedGeneration)?.cancel()
        val connectStartedAt''')
once('''        watchdogJob?.cancel()
        networkLossJob?.cancel()
        recoveryJob?.cancel()
        recoveryJob = null
        releaseWakeLock()''','''        watchdogJob?.cancel()
        networkLossFence.advance(cleanupGeneration)?.cancel()
        recoveryJob?.cancel()
        recoveryJob = null
        releaseWakeLock()''')
once('''    private fun findActiveUpstreamNetwork(excluded: Network? = null): Network? {''','''    private fun findActiveUpstreamNetwork(excluded: Network? = networkLossFence.snapshot(generation)?.network): Network? {''')
once('''                if (UpstreamNetworkSelector.shouldRetrySameNetwork(''','''                if ((reason == "Restored" && OlcboxVpnState.status.value is VpnStatus.Connected) ||
                    UpstreamNetworkSelector.shouldRetrySameNetwork(''')
assert 'networkLossJob?.cancel()' not in s
p.write_text(s)
helper=root/'jvmAndroidMain/kotlin/org/olcbox/app/vpn/service/NetworkLossFence359.kt'
assert not helper.exists()
helper.write_text('''package org.olcbox.app.vpn.service

/** Only token and job references are synchronized; cancel/native calls stay outside. */
internal class NetworkLossFence359<N : Any, J : Any> {
    class Loss<N : Any>(val network: N, val generation: Long)
    data class Change<J : Any>(val accepted: Boolean, val previous: J? = null)
    private data class Entry<N : Any, J : Any>(val loss: Loss<N>, val job: J)
    private var epoch = 0L
    private var pending: Entry<N, J>? = null
    private var returned: Loss<N>? = null

    @Synchronized fun snapshot(generation: Long): Loss<N>? = pending?.loss?.takeIf { epoch == generation }
    @Synchronized fun job(generation: Long): J? = pending?.job?.takeIf { epoch == generation }
    @Synchronized fun owns(loss: Loss<N>): Boolean = epoch == loss.generation && pending?.loss === loss
    @Synchronized fun install(loss: Loss<N>, job: J): Change<J> {
        if (epoch != loss.generation) return Change(false)
        val old = pending?.job
        pending = Entry(loss, job)
        returned = null
        return Change(true, old)
    }
    @Synchronized fun resolve(generation: Long, expected: Loss<N>?): Change<J> {
        if (epoch != generation || pending?.loss !== expected) return Change(false)
        val old = pending?.job
        pending = null
        returned = null
        return Change(true, old)
    }
    @Synchronized fun advance(generation: Long): J? {
        if (generation <= epoch) return null
        val old = pending?.job
        epoch = generation
        pending = null
        returned = null
        return old
    }
    @Synchronized fun noteAvailable(generation: Long, expected: Loss<N>?, network: N) {
        if (epoch == generation && expected != null && pending?.loss === expected && expected.network == network)
            returned = expected
    }
    @Synchronized fun canSelectReturned(generation: Long, expected: Loss<N>?, event: N): Boolean =
        epoch == generation && expected != null && pending?.loss === expected && returned === expected && expected.network == event
}
''')
test=root/'jvmTest/kotlin/org/olcbox/app/vpn/service/NetworkLossFence359Test.kt'
test.parent.mkdir(parents=True,exist_ok=True)
assert not test.exists()
test.write_text('''package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.UpstreamNetworkSelector
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import kotlin.test.assertNull

class NetworkLossFence359Test {
    @Test fun staleSnapshotCannotWinAndTrueReturnSurvivesUnavailableCapabilities() {
        val fence=NetworkLossFence359<String,String>()
        fence.advance(1)
        val a=NetworkLossFence359.Loss("A",1L)
        assertTrue(fence.install(a,"loss-A").accepted)
        val candidates=arrayOf("A","B")
        val score:(String)->Int={if(it=="A")150 else 70}
        assertEquals("A",UpstreamNetworkSelector.selectBest(candidates,null,score))
        assertEquals("B",UpstreamNetworkSelector.selectBest(candidates,a.network,score))
        assertNull(UpstreamNetworkSelector.selectBest(arrayOf("A"),a.network,score))
        assertTrue(fence.owns(a))
        assertFalse(fence.canSelectReturned(1,a,"A"))
        fence.noteAvailable(1,a,"A")
        assertTrue(fence.canSelectReturned(1,a,"A"))
        assertFalse(fence.canSelectReturned(1,a,"B"))
    }
    @Test fun supersededLossCannotCancelCurrentJob() {
        val fence=NetworkLossFence359<String,String>()
        fence.advance(1)
        val a=NetworkLossFence359.Loss("A",1L)
        val b=NetworkLossFence359.Loss("B",1L)
        assertTrue(fence.install(a,"job-A").accepted)
        assertEquals("job-A",fence.install(b,"job-B").previous)
        assertFalse(fence.resolve(1,a).accepted)
        fence.noteAvailable(1,a,"A")
        assertFalse(fence.canSelectReturned(1,b,"B"))
        assertTrue(fence.owns(b))
        assertEquals("job-B",fence.advance(2))
        assertFalse(fence.install(a,"stale").accepted)
        assertFalse(fence.resolve(1,b).accepted)
        assertTrue(fence.resolve(2,null).accepted)
    }
}
''')
print('OBHODUS_359_NETWORK_LOSS_FENCE_SOURCE_PASS')
