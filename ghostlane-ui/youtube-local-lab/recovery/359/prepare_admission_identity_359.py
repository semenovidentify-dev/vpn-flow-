#!/usr/bin/env python3
"""Bind a successful AUTO proof to the physical upstream and exact SOCKS path.
No extra probe for unchanged path; abort a stale attempt before fallback."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src'
p=root/'androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
once('''    private suspend fun verifyTunnel(transportAdmission:Boolean=false): TunnelExit? {
        val verifyingTun = connectionMode == AndroidConnectionMode.Tun
        val bridge = if (verifyingTun) tun2socksThread else null
        val upstream = currentNetwork
        val probeGeneration = generation
        val probePort = activeCorePort ?: socksListenPort
        val probeLogin = upstreamLogin()
        fun pathStillCurrent(): Boolean {
            val current = upstream != null && upstream == currentNetwork &&
                generation == probeGeneration && probePort == (activeCorePort ?: socksListenPort) &&
                probeLogin == upstreamLogin()
            if(!current)return false''','''    private suspend fun verifyTunnel(identity: org.olcbox.app.vpn.AdmissionIdentity359<Network>, transportAdmission:Boolean=false): TunnelExit? {
        val verifyingTun = connectionMode == AndroidConnectionMode.Tun
        val bridge = if (verifyingTun) tun2socksThread else null
        fun pathStillCurrent(): Boolean {
            if (!isAdmissionIdentityCurrent(identity)) return false''')
once('''        val (username, password) = probeLogin''','''        val (username, password) = identity.credentials()''')
once('''                    socksHost = AndroidSocksProxySettings.connectHost(socksListenHost),
                    socksPort = activeCorePort ?: socksListenPort,
                    username = username,
                    password = password
                )
            }
        } finally {
            Log.i("VPNFlowTiming", "verify_ms''','''                    socksHost = AndroidSocksProxySettings.connectHost(identity.socksHost),
                    socksPort = identity.socksPort,
                    username = username,
                    password = password
                )
            }
        } finally {
            Log.i("VPNFlowTiming", "verify_ms''')
once('''            val planner = org.olcbox.app.vpn.ReservePlan338
            if (!planner.eligible(location)) {
                return if (youtubeRtcReady(engine.start(location, upstream, requestedGeneration, setErrorOnFailure),false))
                    TransportAdmission() else null
            }''','''            val planner = org.olcbox.app.vpn.ReservePlan338
            requireAdmissionUpstream(upstream, requestedGeneration)
            if (!planner.eligible(location)) {
                val started = engine.start(location, upstream, requestedGeneration, setErrorOnFailure)
                coroutineContext.ensureActive()
                requireAdmissionUpstream(upstream, requestedGeneration)
                if (!started) return null
                val identity = captureAdmissionIdentity(upstream, requestedGeneration)
                return if (youtubeRtcReady(true,false)) TransportAdmission(identity) else null
            }''')
once('''            var verifiedExit: TunnelExit? = null
            val ready = planner.start(plan, { requestedGeneration == generation }) { next, last ->
                coroutineContext.ensureActive()
                OlcboxVpnState.activeLocation = next''','''            var receipt: TransportAdmission? = null
            val ready = planner.start(plan, { requestedGeneration == generation }) { next, last ->
                coroutineContext.ensureActive()
                requireAdmissionUpstream(upstream, requestedGeneration)
                OlcboxVpnState.activeLocation = next''')
once('''                if (requestedGeneration != generation) false
                else if (!started || last) started else {
                    // Engine readiness means a listening local SOCKS socket,
                    // not that the remote exit answers. Only AUTO can have
                    // a non-final candidate. Use the existing verifier.
                    val exit = verifyTunnel(transportAdmission=true)
                    coroutineContext.ensureActive()
                    if (requestedGeneration != generation) false
                    else if (exit != null) {
                        verifiedExit = exit
                        true
                    } else {''','''                requireAdmissionUpstream(upstream, requestedGeneration)
                if (!started) false else {
                    val identity = captureAdmissionIdentity(upstream, requestedGeneration)
                    if (last) {
                        receipt = TransportAdmission(identity)
                        true
                    } else {
                        // Only AUTO's non-final candidate verifies before HEV;
                        // preserve the same authenticated path throughout.
                        val exit = verifyTunnel(identity, transportAdmission=true)
                        coroutineContext.ensureActive()
                        requireAdmissionUpstream(upstream, requestedGeneration)
                        check(isAdmissionIdentityCurrent(identity)) { "Upstream changed during transport verification" }
                        if (exit != null) {
                            receipt = TransportAdmission(identity, exit)
                            true
                        } else {''')
once('''                        if (requestedGeneration == generation) unbindProcessFromNetwork()
                        false
                    }
                }
            }
            if (!ready && requestedGeneration == generation) OlcboxVpnState.activeLocation = location
            return if (youtubeRtcReady(ready,true)) TransportAdmission(verifiedExit) else null''','''                            if (requestedGeneration == generation) unbindProcessFromNetwork()
                            false
                        }
                    }
                }
            }
            if (!ready && requestedGeneration == generation) OlcboxVpnState.activeLocation = location
            if (!ready) return null
            val admitted = checkNotNull(receipt)
            check(isAdmissionIdentityCurrent(admitted.identity)) { "Upstream changed before admission" }
            return admitted.takeIf { youtubeRtcReady(true,true) }''')
once('''    private data class TransportAdmission(val verifiedExit: TunnelExit? = null)

    // Verification is through the local SOCKS endpoint, not through HEV.
    // If AUTO already verified a non-final candidate, do not repeat the
    // request after bridge/interface setup; still refuse a stopped engine.
    private suspend fun admittedExit(admission: TransportAdmission): TunnelExit? {
        val early = admission.verifiedExit ?: return verifyTunnel()
        return early.takeIf { isActiveTransportRunning() }
    }''','''    private data class TransportAdmission(
        val identity: org.olcbox.app.vpn.AdmissionIdentity359<Network>,
        val verifiedExit: TunnelExit? = null
    )

    private fun requireAdmissionUpstream(upstream: Network, expectedGeneration: Long) {
        if (generation != expectedGeneration) throw CancellationException("Superseded start")
        check(currentNetwork == upstream && networkLossFence.snapshot(expectedGeneration)?.network != upstream) {
            "Upstream network changed during transport start"
        }
    }

    private fun captureAdmissionIdentity(upstream: Network, expectedGeneration: Long): org.olcbox.app.vpn.AdmissionIdentity359<Network> {
        requireAdmissionUpstream(upstream, expectedGeneration)
        return org.olcbox.app.vpn.AdmissionIdentity359(upstream, expectedGeneration, socksListenHost,
            activeCorePort ?: socksListenPort, upstreamLogin()).also {
            check(isAdmissionIdentityCurrent(it)) { "Upstream changed before verification" }
        }
    }

    private fun isAdmissionIdentityCurrent(identity: org.olcbox.app.vpn.AdmissionIdentity359<Network>): Boolean =
        identity.matches(currentNetwork, generation, socksListenHost, activeCorePort ?: socksListenPort, upstreamLogin()) &&
            networkLossFence.snapshot(identity.generation)?.network != identity.network

    // A cached AUTO proof skips a repeat probe only on the exact same live path.
    // A new network/port/login or a retired bridge cannot claim the old exit.
    private suspend fun admittedExit(admission: TransportAdmission): TunnelExit? {
        if (!isAdmissionIdentityCurrent(admission.identity)) return null
        val early = admission.verifiedExit ?: return verifyTunnel(admission.identity)
        return early.takeIf {
            isActiveTransportRunning() && (connectionMode != AndroidConnectionMode.Tun || canReconnectTransportInPlace()) &&
                isAdmissionIdentityCurrent(admission.identity)
        }
    }''')
assert s.count('verifyTunnel(')==3
p.write_text(s)
helper=root/'commonMain/kotlin/org/olcbox/app/vpn/AdmissionIdentity359.kt'
test=root/'commonTest/kotlin/org/olcbox/app/vpn/AdmissionIdentity359Test.kt'
assert not helper.exists() and not test.exists()
helper.write_text('''package org.olcbox.app.vpn

/** Deliberately not a data class: credentials must not appear in debug toString. */
internal class AdmissionIdentity359<N:Any>(
    val network:N, val generation:Long, val socksHost:String, val socksPort:Int,
    private val login:Pair<String,String>
) {
    fun matches(network:N?, generation:Long, host:String, port:Int, login:Pair<String,String>):Boolean =
        this.network==network && this.generation==generation && socksHost==host &&
            socksPort==port && this.login==login
    fun credentials():Pair<String,String> = login
}
''')
test.write_text('''package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse

class AdmissionIdentity359Test {
    @Test fun proofTiedToPhysicalNetworkGenerationAndAuthenticatedEndpoint() {
        val receipt = AdmissionIdentity359("Wifi-A",7L,"127.0.0.1",10808,"user" to "secret")
        assertTrue(receipt.matches("Wifi-A",7L,"127.0.0.1",10808,"user" to "secret"))
        assertFalse(receipt.matches("Wifi-B",7L,"127.0.0.1",10808,"user" to "secret"))
        assertFalse(receipt.matches(null,7L,"127.0.0.1",10808,"user" to "secret"))
        assertFalse(receipt.matches("Wifi-A",8L,"127.0.0.1",10808,"user" to "secret"))
        assertFalse(receipt.matches("Wifi-A",7L,"localhost",10808,"user" to "secret"))
        assertFalse(receipt.matches("Wifi-A",7L,"127.0.0.1",10809,"user" to "secret"))
        assertFalse(receipt.matches("Wifi-A",7L,"127.0.0.1",10808,"new" to "secret"))
        assertFalse(receipt.matches("Wifi-A",7L,"127.0.0.1",10808,"user" to "new"))
        assertFalse(receipt.toString().contains("secret"))
    }
}
''')
print('OBHODUS_359_ADMISSION_IDENTITY_SOURCE_PASS')
