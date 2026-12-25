#!/usr/bin/env python3
"""Fix a real cold-start AUTO false negative: SOCKS pre-admission needs no HEV.
After HEV is started keep the strict bridge ownership check. No extra probes.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
s=p.read_text()
a="""    private suspend fun verifyTunnel(allowExperimentalHold:Boolean=false): TunnelExit? {
        val verifyingTun = connectionMode == AndroidConnectionMode.Tun
        val bridge = if (verifyingTun) tun2socksThread else null
        val upstream = currentNetwork
        val heldRuntime=youtubeRuntime
        val heldTicket=youtubeTicket
        fun pathStillCurrent() = upstream != null && upstream == currentNetwork &&
            (!verifyingTun || (bridge != null && bridge === tun2socksThread && canReconnectTransportInPlace()) ||
                (allowExperimentalHold && heldRuntime!=null && heldTicket!=null && vpnInterface!=null &&
                    heldRuntime===youtubeRuntime && heldRuntime.transitions.read().generation==heldTicket.generation))
        updateNotification("Verifying tunnel...")
        val (username, password) = upstreamLogin()"""
b="""    private suspend fun verifyTunnel(transportAdmission:Boolean=false): TunnelExit? {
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
            if(!current)return false
            // A non-final AUTO candidate is verified directly through its
            // authenticated SOCKS server, before HEV exists. Require its own
            // live transport, not a bridge that cannot have been started yet.
            return org.olcbox.app.vpn.AdmissionPath357.allowed(
                transportAdmission=transportAdmission,
                verifyingTun=verifyingTun,
                engineAlive=if(transportAdmission)isActiveTransportRunning() else true,
                bridgeCurrent=!transportAdmission && bridge!=null &&
                    bridge===tun2socksThread && canReconnectTransportInPlace())
        }
        updateNotification("Verifying tunnel...")
        val (username, password) = probeLogin"""
assert s.count(a)==1
s=s.replace(a,b,1)
a='val exit = verifyTunnel(allowExperimentalHold=true)'
assert s.count(a)==1
s=s.replace(a,'val exit = verifyTunnel(transportAdmission=true)',1)
assert 'allowExperimentalHold' not in s
assert s.count('verifyTunnel(transportAdmission=true)')==1
assert s.count('return early.takeIf { isActiveTransportRunning() }')==1
p.write_text(s)
common=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/AdmissionPath357.kt'
test=root/'sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/AdmissionPath357Test.kt'
assert not common.exists() and not test.exists()
test.parent.mkdir(parents=True,exist_ok=True)
common.write_text("""package org.olcbox.app.vpn

/** Whether the current, already identity-checked path is eligible for a SOCKS probe. */
internal object AdmissionPath357 {
    fun allowed(transportAdmission:Boolean, verifyingTun:Boolean, engineAlive:Boolean, bridgeCurrent:Boolean):Boolean =
        if(transportAdmission) engineAlive else !verifyingTun || bridgeCurrent
}
""")
test.write_text("""package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse

class AdmissionPath357Test {
    @Test fun coldAutoCandidateDoesNotRequireNotYetCreatedBridge() {
        assertTrue(AdmissionPath357.allowed(true,true,true,false))
        assertFalse(AdmissionPath357.allowed(true,true,false,false))
    }
    @Test fun establishedTunStillRequiresCurrentBridge() {
        assertFalse(AdmissionPath357.allowed(false,true,true,false))
        assertTrue(AdmissionPath357.allowed(false,true,true,true))
    }
    @Test fun directProxyVerificationKeepsItsOriginalRule() {
        assertTrue(AdmissionPath357.allowed(false,false,true,false))
        assertFalse(AdmissionPath357.allowed(true,false,false,true))
    }
}
""")
print('OBHODUS_357_COLD_AUTO_ADMISSION_SOURCE_PASS')
