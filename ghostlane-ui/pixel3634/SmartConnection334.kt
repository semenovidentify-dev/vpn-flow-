package org.olcbox.app.vpn

/** Pure, event-driven policy. No timers, Android APIs or transport code. */
internal enum class SmartPhysicalNetwork { Wifi, Cellular, Other, Unknown }
internal enum class SmartTunnelState { Down, Starting, Up, Stopping, Failed }
internal enum class SmartDecision { Nothing, Start, Park, NeedsConsent }
internal data class SmartNetworkSnapshot(
    val activePhysical: SmartPhysicalNetwork,
    val validatedWifi: Boolean,
    val cellularAvailable: Boolean
) {
    fun selected(): SmartPhysicalNetwork = when {
        activePhysical != SmartPhysicalNetwork.Unknown -> activePhysical
        validatedWifi -> SmartPhysicalNetwork.Wifi
        cellularAvailable -> SmartPhysicalNetwork.Cellular
        else -> SmartPhysicalNetwork.Unknown
    }
}

/**
 * Armed is explicit user intent, distinct from the current tunnel state.
 * Manual disconnect disarms; automatic park does not. System always-on
 * and lockdown must take precedence, never stop their tunnel.
 */
internal object SmartConnection334 {
    fun decide(
        armed: Boolean,
        systemManaged: Boolean,
        network: SmartPhysicalNetwork,
        tunnel: SmartTunnelState,
        permission: Boolean,
        startAllowedForEvent: Boolean
    ): SmartDecision {
        if (!armed || systemManaged) return SmartDecision.Nothing
        return when (network) {
            SmartPhysicalNetwork.Wifi ->
                if (tunnel == SmartTunnelState.Up || tunnel == SmartTunnelState.Starting)
                    SmartDecision.Park else SmartDecision.Nothing
            SmartPhysicalNetwork.Cellular -> when {
                tunnel != SmartTunnelState.Down && tunnel != SmartTunnelState.Failed -> SmartDecision.Nothing
                !permission -> SmartDecision.NeedsConsent
                startAllowedForEvent -> SmartDecision.Start
                else -> SmartDecision.Nothing
            }
            else -> SmartDecision.Nothing
        }
    }
}

/**
 * One start attempt per physical-network generation, plus one explicit retry
 * on unlock/foreground. Failure or status broadcasts alone never spin a loop.
 * All methods are called on the same serialized controller thread.
 */
internal class SmartStartGate334 {
    private var network: SmartPhysicalNetwork? = null
    private var attempted = false
    fun observe(next: SmartPhysicalNetwork) {
        if (next != network) {
            network = next
            attempted = false
        }
    }
    fun userPresent() { attempted = false }
    fun mayStart(): Boolean = !attempted
    fun markAttempt() { attempted = true }
    fun disarm() { network = null; attempted = false }
}

/** Permission revocation and another visible VPN always win over an auto start. */
internal object SmartHandoff340 {
    fun canArm(visibleVpn: Boolean, ownUpOrStarting: Boolean): Boolean =
        !visibleVpn || ownUpOrStarting

    fun canAutoStart(armed: Boolean, requested: Boolean, visibleVpn: Boolean, state: SmartTunnelState): Boolean =
        armed && requested && !visibleVpn &&
            (state == SmartTunnelState.Down || state == SmartTunnelState.Failed)
}
