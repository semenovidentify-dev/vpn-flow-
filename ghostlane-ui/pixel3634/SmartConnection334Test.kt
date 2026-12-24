package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SmartConnection334Test {
    private fun decide(net: SmartPhysicalNetwork, state: SmartTunnelState,
        armed: Boolean = true, managed: Boolean = false,
        allowed: Boolean = true, permitted: Boolean = true) =
        SmartConnection334.decide(armed, managed, net, state, permitted, allowed)

    @Test fun anotherVpnSuppressesStartsAndExplicitResume340() {
        for (state in SmartTunnelState.entries) {
            assertFalse(SmartHandoff340.canAutoStart(true, true, true, state))
            // A revoked/disarmed controller cannot wake from network or unlock events.
            assertFalse(SmartHandoff340.canAutoStart(false, false, false, state))
            assertFalse(SmartHandoff340.canAutoStart(true, false, false, state))
        }
        assertFalse(SmartHandoff340.canArm(true, false))
        assertTrue(SmartHandoff340.canArm(false, false))
        assertTrue(SmartHandoff340.canArm(true, true))
        assertTrue(SmartHandoff340.canAutoStart(true, true, false, SmartTunnelState.Down))
        assertTrue(SmartHandoff340.canAutoStart(true, true, false, SmartTunnelState.Failed))
        for (state in listOf(SmartTunnelState.Up, SmartTunnelState.Starting, SmartTunnelState.Stopping))
            assertFalse(SmartHandoff340.canAutoStart(true, true, false, state))
    }
    @Test fun handoffDoesNotOverrideExplicitDisarmAcrossNetworks340() {
        val gate = SmartStartGate334()
        gate.observe(SmartPhysicalNetwork.Cellular)
        gate.markAttempt()
        gate.observe(SmartPhysicalNetwork.Wifi)
        gate.observe(SmartPhysicalNetwork.Cellular)
        gate.userPresent()
        assertTrue(gate.mayStart())
        assertFalse(SmartHandoff340.canAutoStart(false, false, false, SmartTunnelState.Down))
        assertTrue(SmartHandoff340.canAutoStart(true, true, false, SmartTunnelState.Down))
    }
    @Test fun wifiParksAnActiveOrConnectingTunnel() {
        for (s in listOf(SmartTunnelState.Up, SmartTunnelState.Starting))
            assertEquals(SmartDecision.Park, decide(SmartPhysicalNetwork.Wifi, s))
        for (s in listOf(SmartTunnelState.Down, SmartTunnelState.Stopping, SmartTunnelState.Failed))
            assertEquals(SmartDecision.Nothing, decide(SmartPhysicalNetwork.Wifi, s))
    }
    @Test fun cellularStartsOnceAndNeverStartsDuringShutdown() {
        assertEquals(SmartDecision.Start, decide(SmartPhysicalNetwork.Cellular, SmartTunnelState.Down))
        assertEquals(SmartDecision.Start, decide(SmartPhysicalNetwork.Cellular, SmartTunnelState.Failed))
        for (s in listOf(SmartTunnelState.Up, SmartTunnelState.Starting, SmartTunnelState.Stopping))
            assertEquals(SmartDecision.Nothing, decide(SmartPhysicalNetwork.Cellular, s))
        assertEquals(SmartDecision.Nothing, decide(SmartPhysicalNetwork.Cellular, SmartTunnelState.Failed, allowed = false))
    }
    @Test fun manualStopAndSystemVpnAreNeverOverridden() {
        for (net in SmartPhysicalNetwork.entries) for (s in SmartTunnelState.entries) {
            assertEquals(SmartDecision.Nothing, decide(net, s, armed = false))
            assertEquals(SmartDecision.Nothing, decide(net, s, managed = true))
        }
    }
    @Test fun permissionFailureDoesNotStartOrOpenUi() {
        assertEquals(SmartDecision.NeedsConsent, decide(SmartPhysicalNetwork.Cellular, SmartTunnelState.Down, permitted = false))
    }
    @Test fun vpnVirtualNetworkDoesNotMaskPhysicalWifiOrCellular() {
        assertEquals(SmartPhysicalNetwork.Wifi, SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, true, true).selected())
        assertEquals(SmartPhysicalNetwork.Cellular, SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, true).selected())
        assertEquals(SmartPhysicalNetwork.Cellular, SmartNetworkSnapshot(SmartPhysicalNetwork.Cellular, true, true).selected())
        assertEquals(SmartPhysicalNetwork.Unknown, SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, false).selected())
    }
    @Test fun lossAndOtherNetworksDoNotCreateStartOrStopStorms() {
        for (net in listOf(SmartPhysicalNetwork.Unknown, SmartPhysicalNetwork.Other))
            for (s in SmartTunnelState.entries)
                assertEquals(SmartDecision.Nothing, decide(net,s))
    }
    @Test fun duplicateEventsAreCoalescedAndUnlockRearmsOneAttempt() {
        val gate = SmartStartGate334()
        gate.observe(SmartPhysicalNetwork.Cellular)
        assertTrue(gate.mayStart())
        gate.markAttempt()
        repeat(100) { gate.observe(SmartPhysicalNetwork.Cellular); assertFalse(gate.mayStart()) }
        gate.userPresent()
        assertTrue(gate.mayStart())
        gate.markAttempt()
        gate.observe(SmartPhysicalNetwork.Wifi)
        gate.observe(SmartPhysicalNetwork.Cellular)
        assertTrue(gate.mayStart())
        gate.markAttempt()
        gate.disarm()
        assertTrue(gate.mayStart())
    }
}
