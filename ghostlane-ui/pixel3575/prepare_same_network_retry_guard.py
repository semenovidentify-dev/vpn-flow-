#!/usr/bin/env python3
"""313 post-3574: preserve pending recovery on repeated same-network notifications."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
for name, old, new in [
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                if (OlcboxVpnState.status.value is VpnStatus.Reconnecting &&\n                    startupJob?.isActive != true && recoveryJob?.isActive != true\n                ) {", "                // A capabilities callback on the same network is not a new\n                // network. Do not replace an already scheduled retry, which\n                // may be using the bounded exponential recovery backoff.\n                if (UpstreamNetworkSelector.shouldRetrySameNetwork(\n                        reconnecting = OlcboxVpnState.status.value is VpnStatus.Reconnecting,\n                        starting = startupJob?.isActive == true,\n                        retryScheduled = recoveryJob?.isActive == true\n                    )\n                ) {"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt", "internal object UpstreamNetworkSelector {\n    fun selectIndex", "internal object UpstreamNetworkSelector {\n    // A genuinely different upstream is handled separately by the service.\n    fun shouldRetrySameNetwork(reconnecting: Boolean, starting: Boolean, retryScheduled: Boolean): Boolean =\n        reconnecting && !starting && !retryScheduled\n\n    fun selectIndex"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt", "    @Test\n    fun prefersActiveUnvalidatedCellularOverInactiveValidatedWifi()", "    @Test\n    fun pixel3575SameNetworkCallbacksRespectPendingRecovery() {\n        for (reconnecting in listOf(false, true)) {\n            for (starting in listOf(false, true)) {\n                for (scheduled in listOf(false, true)) {\n                    assertEquals(reconnecting && !starting && !scheduled,\n                        UpstreamNetworkSelector.shouldRetrySameNetwork(reconnecting, starting, scheduled))\n                }\n            }\n        }\n        // Model a burst of capabilities callbacks during a delayed retry.\n        // Each event must leave the existing retry alone.\n        var newRetries = 0\n        repeat(1_000) {\n            if (UpstreamNetworkSelector.shouldRetrySameNetwork(true, false, true)) newRetries++\n        }\n        assertEquals(0, newRetries)\n        // Once the job is no longer scheduled, a fresh availability event\n        // can recover the same network. An active start never duplicates it.\n        assertEquals(true, UpstreamNetworkSelector.shouldRetrySameNetwork(true, false, false))\n        assertEquals(false, UpstreamNetworkSelector.shouldRetrySameNetwork(true, true, false))\n    }\n\n    @Test\n    fun prefersActiveUnvalidatedCellularOverInactiveValidatedWifi()"),
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3575 anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_313_SAME_NETWORK_SCOPE", p.relative_to(root))
print("OBHODUS_313_SAME_NETWORK PASS")
