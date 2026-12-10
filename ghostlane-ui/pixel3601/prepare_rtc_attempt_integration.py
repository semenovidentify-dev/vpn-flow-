#!/usr/bin/env python3
"""317 candidate only: apply after preflight_316 on a disposable tree.
Not selected by the current CI; does not launch a build.
"""
import sys
from pathlib import Path

if sys.flags.optimize:
    raise SystemExit("3601 requires assertions")
root = Path(sys.argv[1])
helper = Path(__file__).resolve().parents[1] / "pixel3600" / "RtcAttemptGate.kt"
edits = [
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "    @Volatile private var generation = 0L",
    "    private val rtcHealth = RtcAttemptGate()\n    private val generation: Long get() = rtcHealth.generation"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "    @Volatile\n    private var lastRtcConnectedAtMs = 0L\n    @Volatile\n    private var lastRtcFailureAtMs = 0L\n    @Volatile\n    private var rtcFailureCount = 0\n",
    ""
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "        val requestedGeneration = ++generation",
    "        val requestedGeneration = rtcHealth.advanceGeneration()"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "        val cleanupGeneration = ++generation",
    "        val cleanupGeneration = rtcHealth.advanceGeneration()"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "        override fun handleRtcLine(line: String, expectedGeneration: Long) =\n            this@OlcboxVpnService.handleRtcLine(line, expectedGeneration)\n        override fun resetRtcHealthState() = this@OlcboxVpnService.resetRtcHealthState()\n        override fun markRtcConnected() = this@OlcboxVpnService.markRtcConnected()",
    "        override fun handleRtcLine(line: String, attempt: RtcAttemptGate.Attempt) =\n            this@OlcboxVpnService.handleRtcLine(line, attempt)\n        override fun beginRtcAttempt(expectedGeneration: Long, resetAt: Long) =\n            rtcHealth.beginAttempt(expectedGeneration, resetAt)\n        override fun endRtcAttempt(attempt: RtcAttemptGate.Attempt) = rtcHealth.endAttempt(attempt)\n        override fun markRtcConnected(attempt: RtcAttemptGate.Attempt) =\n            this@OlcboxVpnService.markRtcConnected(attempt)"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "    private fun handleRtcLine(line: String, expectedGeneration: Long) {\n        if (generation != expectedGeneration) return",
    "    private fun handleRtcLine(line: String, attempt: RtcAttemptGate.Attempt) {\n        if (generation != attempt.generation) return"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "            if (generation == expectedGeneration) markRtcConnected()",
    "            markRtcConnected(attempt)"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "                threshold = RTC_FAILED_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration",
    "                threshold = RTC_FAILED_RECOVERY_THRESHOLD,\n                attempt = attempt"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "                threshold = RTC_CLOSED_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration",
    "                threshold = RTC_CLOSED_RECOVERY_THRESHOLD,\n                attempt = attempt"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,\n                expectedGeneration = expectedGeneration",
    "                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,\n                attempt = attempt"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "    private fun markRtcConnected() {\n        lastRtcConnectedAtMs = android.os.SystemClock.elapsedRealtime()\n        lastRtcFailureAtMs = 0L\n        rtcFailureCount = 0\n    }\n\n    private fun resetRtcHealthState() {\n        lastRtcConnectedAtMs = android.os.SystemClock.elapsedRealtime()\n        lastRtcFailureAtMs = 0L\n        rtcFailureCount = 0\n    }\n\n    private fun noteRtcFailure(\n        reason: String,\n        fullRestart: Boolean,\n        threshold: Int,\n        expectedGeneration: Long\n    ) {\n        if (generation != expectedGeneration || OlcboxVpnState.status.value !is VpnStatus.Connected) return\n\n        val now = android.os.SystemClock.elapsedRealtime()\n        if (now - lastRtcConnectedAtMs < RTC_RECOVERY_GRACE_MS) return\n\n        rtcFailureCount = if (now - lastRtcFailureAtMs <= RTC_FAILURE_WINDOW_MS) {\n            rtcFailureCount + 1\n        } else {\n            1\n        }\n        lastRtcFailureAtMs = now\n\n        if (rtcFailureCount >= threshold) {\n            requestTransportRecovery(reason, fullRestart, expectedGeneration = expectedGeneration)\n        }\n    }",
    "    private fun markRtcConnected(attempt: RtcAttemptGate.Attempt): Boolean =\n        rtcHealth.markConnected(attempt, android.os.SystemClock.elapsedRealtime())\n\n    private fun noteRtcFailure(\n        reason: String,\n        fullRestart: Boolean,\n        threshold: Int,\n        attempt: RtcAttemptGate.Attempt\n    ) {\n        if (generation != attempt.generation || OlcboxVpnState.status.value !is VpnStatus.Connected) return\n        val now = android.os.SystemClock.elapsedRealtime()\n        if (rtcHealth.noteFailure(attempt, now, RTC_RECOVERY_GRACE_MS, RTC_FAILURE_WINDOW_MS, threshold)) {\n            requestTransportRecovery(reason, fullRestart, expectedGeneration = attempt.generation, expectedAttempt = attempt)\n        }\n    }"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "        expectedGeneration: Long = generation\n    ) {\n        if (generation != expectedGeneration) return\n        val status = OlcboxVpnState.status.value",
    "        expectedGeneration: Long = generation,\n        expectedAttempt: RtcAttemptGate.Attempt? = null\n    ) {\n        if (generation != expectedGeneration || (expectedAttempt != null && !rtcHealth.isCurrent(expectedAttempt))) return\n        val status = OlcboxVpnState.status.value"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "        val recoveryGeneration = expectedGeneration\n        if (generation != recoveryGeneration) return",
    "        val recoveryGeneration = expectedGeneration\n        if (generation != recoveryGeneration || (expectedAttempt != null && !rtcHealth.isCurrent(expectedAttempt))) return"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "            if (generation != recoveryGeneration) return@launch\n            val currentStatus",
    "            if (generation != recoveryGeneration || (expectedAttempt != null && !rtcHealth.isCurrent(expectedAttempt))) return@launch\n            val currentStatus"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/EngineSession.kt",
    "import org.olcbox.app.vpn.VpnStatus\n",
    "import org.olcbox.app.vpn.VpnStatus\nimport org.olcbox.app.vpn.service.RtcAttemptGate\n"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/EngineSession.kt",
    "    fun handleRtcLine(line: String, expectedGeneration: Long)\n    fun resetRtcHealthState()\n    fun markRtcConnected()",
    "    fun handleRtcLine(line: String, attempt: RtcAttemptGate.Attempt)\n    fun beginRtcAttempt(expectedGeneration: Long, resetAt: Long): RtcAttemptGate.Attempt?\n    fun endRtcAttempt(attempt: RtcAttemptGate.Attempt): Boolean\n    fun markRtcConnected(attempt: RtcAttemptGate.Attempt): Boolean"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "import org.olcbox.app.vpn.service.RustCore\n",
    "import org.olcbox.app.vpn.service.RtcAttemptGate\nimport org.olcbox.app.vpn.service.RustCore\n"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "    @Volatile private var rustRoomKeeper: OlcrtcRoomKeeper? = null\n",
    "    @Volatile private var rustRoomKeeper: OlcrtcRoomKeeper? = null\n    // Only read or written under rustKeeperLock; callbacks retain their local token.\n    private var rtcAttempt: RtcAttemptGate.Attempt? = null\n"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "        resetRtcHealthState()\n        waitForSocksPortReleased",
    "        val rtcResetAt = SystemClock.elapsedRealtime()\n        waitForSocksPortReleased"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "        val keeper = startRustRoomKeeper(backend, config)\n        val engineAt",
    "        val keeper = startRustRoomKeeper(backend, config)\n        val attempt = synchronized(rustKeeperLock) {\n            check(rustRoomKeeper === keeper) { \"olcRTC keeper superseded\" }\n            checkNotNull(beginRtcAttempt(requestedGeneration, rtcResetAt)) { \"olcRTC start superseded\" }\n                .also { rtcAttempt = it }\n        }\n        val engineAt"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "if (rustRoomKeeper === keeper) handleRtcLine(line, requestedGeneration)",
    "if (rustRoomKeeper === keeper) handleRtcLine(line, attempt)"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "        markRtcConnected()\n        keeper.armed()",
    "        check(markRtcConnected(attempt)) { \"olcRTC attempt superseded\" }\n        keeper.armed()"
  ],
  [
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
    "        rustRoomsJob?.cancel()\n        rustRoomsJob = null\n        rustRoomKeeper?.stop()\n        rustRoomKeeper = null",
    "        // Invalidate ownership before cancellation can emit another callback.\n        val oldKeeper = rustRoomKeeper\n        rtcAttempt?.let { endRtcAttempt(it) }\n        rtcAttempt = null\n        rustRoomKeeper = null\n        rustRoomsJob?.cancel()\n        rustRoomsJob = null\n        oldKeeper?.stop()"
  ]
]
pending = {}
for path, before, after in edits:
    p = root / path
    source = pending[p] if p in pending else p.read_text()
    assert source.count(before) == 1, (path, before[:100])
    pending[p] = source.replace(before, after, 1)
target = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/RtcAttemptGate.kt"
assert not target.exists(), target
assert len(pending) == 3
for path, source in pending.items():
    assert "resetRtcHealthState(" not in source and "markRtcConnected()" not in source
    assert "++generation" not in source and "lastRtcConnectedAtMs" not in source
    assert "rtcFailureCount" not in source
pending[target] = helper.read_text()
for path, source in pending.items():
    path.write_text(source)
    print("OBHODUS_317_RTC_SCOPE", path.relative_to(root))
print("OBHODUS_317_RTC_SOURCE PASS")
