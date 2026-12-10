#!/usr/bin/env python3
"""3605: compose after 3601; replace 3603, never run both. Source-only."""
import sys
from pathlib import Path
if sys.flags.optimize:
    raise SystemExit("3605 requires assertions")
root = Path(sys.argv[1])
p = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
gate = p.parent / "RtcAttemptGate.kt"
slot = p.parent / "GenerationRecoverySlot.kt"
assert not slot.exists() and not (p.parent / "RecoveryJobSlot.kt").exists()
here = Path(__file__).resolve().parent
assert gate.read_text() == (here.parent / "pixel3600" / "RtcAttemptGate.kt").read_text()
source = p.read_text()
edits = [
  [
    "import kotlinx.coroutines.CoroutineScope\n",
    "import kotlinx.coroutines.CoroutineScope\nimport kotlinx.coroutines.CoroutineStart\n",
    1
  ],
  [
    "    private var recoveryJob: Job? = null\n",
    "",
    1
  ],
  [
    "    private val rtcHealth = RtcAttemptGate()\n",
    "    private val rtcHealth = RtcAttemptGate()\n    private val recoverySlot = GenerationRecoverySlot(rtcHealth)\n",
    1
  ],
  [
    "recoveryJob?.isActive == true",
    "recoverySlot.hasPending()",
    2
  ],
  [
    "        val previousStartupJob = startupJob\n",
    "        val requestedGeneration = rtcHealth.advanceGeneration()\n        recoverySlot.retireObsolete()\n        val previousStartupJob = startupJob\n",
    1
  ],
  [
    "        val requestedGeneration = rtcHealth.advanceGeneration()\n        val connectStartedAt",
    "        val connectStartedAt",
    1
  ],
  [
    "        val cleanupGeneration = rtcHealth.advanceGeneration()\n",
    "        val cleanupGeneration = rtcHealth.advanceGeneration()\n        recoverySlot.retireObsolete()\n",
    1
  ],
  [
    "        recoveryJob?.cancel()\n        recoveryJob = null\n",
    "",
    3
  ],
  [
    "                stopMobileAndWait()\n                resetRecoveryState()",
    "                stopMobileAndWait()\n                resetRecoveryState(cleanupGeneration)",
    1
  ],
  [
    "            resetRecoveryState()",
    "            resetRecoveryState(requestedGeneration)",
    4
  ],
  [
    "        resetRecoveryState()\n",
    "        resetRecoveryState(requestedGeneration)\n",
    1
  ],
  [
    "    private fun resetRecoveryState() {\n        outage = null\n        recoveryRequestedForGeneration = 0L\n        reconnectAttempt = 0\n    }",
    "    private fun resetRecoveryState(expectedGeneration: Long) {\n        recoverySlot.resetForGeneration(expectedGeneration) {\n            outage = null\n            recoveryRequestedForGeneration = 0L\n            reconnectAttempt = 0\n        }\n    }",
    1
  ],
  [
    "        recoveryJob?.cancel()\n        if (setReconnectingImmediately",
    "        if (setReconnectingImmediately",
    1
  ],
  [
    "        val delayMs = nextReconnectRetryDelay(baseDelayMs)\n        recoveryJob?.cancel()",
    "        var delayMs = 0L\n        if (!rtcHealth.withOwner(requestedGeneration, null) {\n            delayMs = nextReconnectRetryDelay(baseDelayMs)\n        }) return",
    1
  ],
  [
    "        recoveryJob = scope.launch {",
    "        val recovery = scope.launch(start = CoroutineStart.LAZY) {",
    2
  ],
  [
    "            recoveryRequestedForGeneration = recoveryGeneration\n",
    "            if (!recoverySlot.claim(recoveryGeneration, expectedAttempt, checkNotNull(coroutineContext[Job]))) return@launch\n            coroutineContext.ensureActive()\n            if (!rtcHealth.withOwner(recoveryGeneration, expectedAttempt) {\n                recoveryRequestedForGeneration = recoveryGeneration\n            }) return@launch\n",
    1
  ],
  [
    "            recoveryJob = null\n            startTunnel(isMigration = true, forceFullRestart = fullRestart)\n        }",
    "            if (generation != recoveryGeneration || (expectedAttempt != null && !rtcHealth.isCurrent(expectedAttempt))) return@launch\n            startTunnel(isMigration = true, forceFullRestart = fullRestart)\n        }\n        recoverySlot.install(recoveryGeneration, expectedAttempt, recovery)",
    1
  ],
  [
    "            recoveryJob = null\n            startTunnel(isMigration = true)\n        }",
    "            if (!recoverySlot.claim(requestedGeneration, null, checkNotNull(coroutineContext[Job]))) return@launch\n            coroutineContext.ensureActive()\n            if (generation != requestedGeneration) return@launch\n            startTunnel(isMigration = true)\n        }\n        recoverySlot.install(requestedGeneration, null, recovery)",
    1
  ]
]
for before, after, count in edits:
    assert source.count(before) == count, (before, source.count(before), count)
    source = source.replace(before, after)
assert "recoveryJob" not in source and "resetRecoveryState()" not in source
assert "import kotlinx.coroutines.ensureActive" in source
p.write_text(source)
gate.write_text((here.parent / "pixel3604" / "RtcAttemptGate.kt").read_text())
slot.write_text((here / "GenerationRecoverySlot.kt").read_text())
print("OBHODUS_317_SCOPED_RECOVERY_SOURCE PASS")
