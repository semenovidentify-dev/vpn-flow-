package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.UpstreamTransport

/** Scope: explicit RTC LTE intent, not the general physical network policy. */
internal object ExplicitLteRecovery372 {
    enum class Action { Proceed, Wait, RejectFirstStart }

    fun mayUse(requested: Boolean, transport: UpstreamTransport?): Boolean =
        !requested || transport == UpstreamTransport.Cellular

    fun decide(requested: Boolean, transport: UpstreamTransport?, interfaceHeld: Boolean,
               restarting: Boolean): Action = when {
        mayUse(requested, transport) -> Action.Proceed
        interfaceHeld && restarting -> Action.Wait
        else -> Action.RejectFirstStart
    }
}
