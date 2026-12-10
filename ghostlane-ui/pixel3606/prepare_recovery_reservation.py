#!/usr/bin/env python3
"""3606: run after 3601 + 3605 on a disposable composed tree."""
import sys
from pathlib import Path
if sys.flags.optimize:
    raise SystemExit("3606 requires assertions")
root = Path(sys.argv[1])
p = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
gate = p.parent / "RtcAttemptGate.kt"
here = Path(__file__).resolve().parent
assert gate.read_text() == (here.parent / "pixel3604" / "RtcAttemptGate.kt").read_text()
source = p.read_text()
edits = [
  [
    "        isRestart: Boolean = false\n    ) {\n        val requestedGeneration = rtcHealth.advanceGeneration()",
    "        isRestart: Boolean = false,\n        recoveryGeneration: Long? = null,\n        recoveryAttempt: RtcAttemptGate.Attempt? = null\n    ) {\n        val requestedGeneration = if (recoveryGeneration == null) {\n            rtcHealth.advanceGeneration()\n        } else {\n            rtcHealth.advanceIfOwned(recoveryGeneration, recoveryAttempt) ?: return\n        }"
  ],
  [
    "            startTunnel(isMigration = true, forceFullRestart = fullRestart)\n",
    "            startTunnel(isMigration = true, forceFullRestart = fullRestart,\n                recoveryGeneration = recoveryGeneration, recoveryAttempt = expectedAttempt)\n"
  ],
  [
    "            startTunnel(isMigration = true)\n",
    "            startTunnel(isMigration = true, recoveryGeneration = requestedGeneration)\n"
  ]
]
for before, after in edits:
    assert source.count(before) == 1, (before, source.count(before))
    source = source.replace(before, after, 1)
assert source.count("rtcHealth.advanceIfOwned(recoveryGeneration, recoveryAttempt)") == 1
assert source.count("recoveryGeneration = requestedGeneration)") == 1
assert source.count("recoveryGeneration = recoveryGeneration, recoveryAttempt = expectedAttempt)") == 1
p.write_text(source)
gate.write_text((here / "RtcAttemptGate.kt").read_text())
print("OBHODUS_317_RECOVERY_RESERVATION_SOURCE PASS")
