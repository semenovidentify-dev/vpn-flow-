#!/usr/bin/env python3
"""316: discard obsolete RTC health events before logging and recovery."""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("316 requires assertions")
root = Path(sys.argv[1])
pending = {}
edits = [
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "    private var generation = 0L", "    @Volatile private var generation = 0L"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/EngineSession.kt", "    fun handleRtcLine(line: String)", "    fun handleRtcLine(line: String, expectedGeneration: Long)"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "        override fun handleRtcLine(line: String) = this@OlcboxVpnService.handleRtcLine(line)", "        override fun handleRtcLine(line: String, expectedGeneration: Long) =\n            this@OlcboxVpnService.handleRtcLine(line, expectedGeneration)"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt", "            log = phaseLog@{ msg ->\n                val line = msg.trimEnd()\n                if (line.startsWith(\"vpnflow_phase \", 20)) {\n                    val timing = nativePhase.matchEntire(line.substring(20))\n                    if (timing != null) {\n                        android.util.Log.i(\"VPNFlowTiming\", \"${timing.groupValues[1]}_ms=${timing.groupValues[2]}\")\n                        return@phaseLog\n                    }\n                }\n                // addLog already scrubs and writes to logcat. Keep RTC recovery input intact.\n                addLog(\"rtc: $line\")\n                handleRtcLine(line)\n            },", "            log = phaseLog@{ msg ->\n                // Ignore queued callbacks from a replaced transport, before\n                // string processing, timing output, or recovery decisions.\n                if (requestedGeneration != generation || rustRoomKeeper !== keeper) return@phaseLog\n                val line = msg.trimEnd()\n                if (line.startsWith(\"vpnflow_phase \", 20)) {\n                    val timing = nativePhase.matchEntire(line.substring(20))\n                    if (timing != null) {\n                        android.util.Log.i(\"VPNFlowTiming\", \"${timing.groupValues[1]}_ms=${timing.groupValues[2]}\")\n                        return@phaseLog\n                    }\n                }\n                // addLog already scrubs and writes to logcat. Keep RTC recovery input intact.\n                addLog(\"rtc: $line\")\n                if (rustRoomKeeper === keeper) handleRtcLine(line, requestedGeneration)\n            },"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "    private fun handleRtcLine(line: String) {\n        val lowerLine = line.lowercase()", "    private fun handleRtcLine(line: String, expectedGeneration: Long) {\n        if (generation != expectedGeneration) return\n        val lowerLine = line.lowercase()"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "            lowerLine.contains(\"socks5 server listening\")\n        ) {\n            markRtcConnected()", "            lowerLine.contains(\"socks5 server listening\")\n        ) {\n            if (generation == expectedGeneration) markRtcConnected()"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                threshold = RTC_FAILED_RECOVERY_THRESHOLD\n            )", "                threshold = RTC_FAILED_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration\n            )"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                threshold = RTC_CLOSED_RECOVERY_THRESHOLD\n            )", "                threshold = RTC_CLOSED_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration\n            )"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD\n            )", "                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration\n            )"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "        threshold: Int\n    ) {\n        if (OlcboxVpnState.status.value !is VpnStatus.Connected) return\n\n        val now = android.os.SystemClock.elapsedRealtime()", "        threshold: Int,\n        expectedGeneration: Long\n    ) {\n        if (generation != expectedGeneration || OlcboxVpnState.status.value !is VpnStatus.Connected) return\n\n        val now = android.os.SystemClock.elapsedRealtime()"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "            requestTransportRecovery(reason, fullRestart)\n        }\n    }", "            requestTransportRecovery(reason, fullRestart, expectedGeneration = expectedGeneration)\n        }\n    }"),
]
for name, old, new in edits:
    p = root / name
    s = pending[p] if p in pending else p.read_text()
    assert s.count(old) == 1, (name, old[:100])
    pending[p] = s.replace(old, new, 1)
service = pending[root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"]
engine = pending[root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt"]
assert "handleRtcLine(line)" not in engine and "handleRtcLine(line)" not in service
assert engine.count("if (requestedGeneration != generation || rustRoomKeeper !== keeper) return@phaseLog") == 1
assert engine.count("nativePhase.matchEntire(line.substring(20))") == 1
assert engine.count("if (rustRoomKeeper === keeper) handleRtcLine(line, requestedGeneration)") == 1
assert "requestTransportRecovery(reason, fullRestart, expectedGeneration = expectedGeneration)" in service
assert len(pending) == 3
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_316_RTC_EVENT_SCOPE", p.relative_to(root))
print("OBHODUS_316_RTC_EVENT_SOURCE PASS")
