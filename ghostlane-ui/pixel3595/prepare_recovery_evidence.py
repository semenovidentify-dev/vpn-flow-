#!/usr/bin/env python3
"""316: consecutive TUN evidence and one local liveness check per tick."""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("316 requires assertions")
root = Path(sys.argv[1])
pending = {}
edits = [
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/service/TunStallTracker.kt", "        } else if (rxDelta > 0L || txDelta == 0L) {\n            stalledSamples = 0\n        }", "        } else {\n            // Require consecutive high-TX/no-RX samples. Low traffic and\n            // a failed liveness check are not evidence of a stalled tunnel.\n            stalledSamples = 0\n        }"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/service/TunStallTracker.kt", "    /** A missing counter read is skipped by the caller. Only probe suspicious samples. */", "    /** A missing read or upstream change breaks the evidence streak. */\n    fun missingSample() {\n        initialized = false\n        stalledSamples = 0\n    }\n\n    /** Only evaluate transport liveness for a qualifying sample. */"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/service/TunStallTrackerTest.kt", "    fun smallPositiveSamplesAndFailedProbePreserveExistingStreak() {\n        val tracker = TunStallTracker(8, 3)\n        tracker.observe(0, 0) { false }\n        tracker.observe(8, 0) { true }\n        assertFalse(tracker.observe(9, 0) { error(\"small sample must not probe\") })\n        assertFalse(tracker.observe(17, 0) { false })\n        assertFalse(tracker.observe(25, 0) { true })\n        assertTrue(tracker.observe(33, 0) { true })\n    }", "    fun pixel3595SmallSamplesBreakStreakAndDoNotProbe() {\n        val tracker = TunStallTracker(8, 3)\n        tracker.observe(0, 0) { false }\n        assertFalse(tracker.observe(8, 0) { true })\n        assertFalse(tracker.observe(16, 0) { true })\n        assertFalse(tracker.observe(17, 0) { error(\"small sample must not probe\") })\n        assertFalse(tracker.observe(25, 0) { true })\n        assertFalse(tracker.observe(33, 0) { true })\n        assertTrue(tracker.observe(41, 0) { true })\n    }\n\n    @Test\n    fun pixel3595FailedLivenessBreaksStreak() {\n        val tracker = TunStallTracker(8, 3)\n        tracker.observe(0, 0) { false }\n        tracker.observe(8, 0) { true }\n        tracker.observe(16, 0) { true }\n        assertFalse(tracker.observe(24, 0) { false })\n        assertFalse(tracker.observe(32, 0) { true })\n        assertFalse(tracker.observe(40, 0) { true })\n        assertTrue(tracker.observe(48, 0) { true })\n    }\n\n    @Test\n    fun pixel3595MissingReadDiscardsBaselineAndStreak() {\n        val tracker = TunStallTracker(8, 3)\n        tracker.observe(0, 0) { false }\n        tracker.observe(8, 0) { true }\n        tracker.observe(16, 0) { true }\n        tracker.missingSample()\n        assertFalse(tracker.observe(1000, 0) { error(\"fresh baseline must not probe\") })\n        assertFalse(tracker.observe(1008, 0) { true })\n        assertFalse(tracker.observe(1016, 0) { true })\n        assertTrue(tracker.observe(1024, 0) { true })\n    }"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                if (stats != null && stallTracker.observe(stats.txPackets, stats.rxPackets) { isActiveTransportRunning() }) {", "                if (!stillCurrent()) return@launch\n                if (mode == AndroidConnectionMode.Tun && stats == null) stallTracker.missingSample()\n                // The same watchdog tick already checked the local SOCKS\n                // greeting; no second socket or blocking probe is needed.\n                if (stats != null && stallTracker.observe(stats.txPackets, stats.rxPackets) { transportRunning }) {"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                        addLog(\"Watchdog: refreshed Wi-Fi upstream\")\n                        continue", "                        addLog(\"Watchdog: refreshed Wi-Fi upstream\")\n                        stallTracker.missingSample()\n                        continue"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "            addLog(\"$reason; reconnecting transport\")\n            recoveryJob = null", "            // Event-only, fixed categories: never log a room link, peer key,\n            // address, raw exception, or user traffic. No periodic diagnostic.\n            val trigger = when (reason) {\n                \"TUN traffic stalled\" -> \"tun_stall\"\n                \"No upstream network\", \"Network available\", \"Upstream network changed\" -> \"network\"\n                \"tun2socks stopped\", \"SOCKS port unavailable\" -> \"bridge\"\n                \"core transport stopped\", \"olcRTC stopped\" -> \"local_transport\"\n                else -> \"other\"\n            }\n            Log.i(\"VPNFlowRecovery\", \"trigger=$trigger full_restart=$fullRestart\")\n            addLog(\"$reason; reconnecting transport\")\n            recoveryJob = null"),
]
for name, old, new in edits:
    p = root / name
    s = pending[p] if p in pending else p.read_text()
    assert s.count(old) == 1, (name, old[:100])
    pending[p] = s.replace(old, new, 1)
service = pending[root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"]
start = service.index("private fun startWatchdog()")
end = service.index("\n    }\n", start)
watchdog = service[start:end]
assert watchdog.count("isActiveTransportRunning()") == 1
assert watchdog.count("readTun2SocksStats()") == 2  # baseline + existing tick
assert "delay(WATCHDOG_INTERVAL_MS)" in watchdog
assert 'requestTransportRecovery("TUN traffic stalled", fullRestart = false, expectedGeneration = watchdogGeneration)' in watchdog
assert "private const val WATCHDOG_INTERVAL_MS = 15_000L" in service
assert "private const val WATCHDOG_STALLED_TX_PACKET_DELTA = 8L" in service
assert "private const val WATCHDOG_STALLED_SAMPLE_LIMIT = 3" in service
assert service.count('Log.i("VPNFlowRecovery",') == 1
assert len(pending) == 3
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_316_RECOVERY_SCOPE", p.relative_to(root))
print("OBHODUS_316_RECOVERY_SOURCE PASS")
