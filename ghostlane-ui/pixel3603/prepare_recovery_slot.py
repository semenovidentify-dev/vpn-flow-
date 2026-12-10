#!/usr/bin/env python3
"""Candidate 3603; after 3601, disposable composed tree only."""
import sys
from pathlib import Path
if sys.flags.optimize:
    raise SystemExit("3603 requires assertions")
root = Path(sys.argv[1])
p = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
source = p.read_text()
edits = [
  [
    "import kotlinx.coroutines.CoroutineScope\n",
    "import kotlinx.coroutines.CoroutineScope\nimport kotlinx.coroutines.CoroutineStart\n",
    1
  ],
  [
    "    private var recoveryJob: Job? = null",
    "    private val recoverySlot = RecoveryJobSlot()",
    1
  ],
  [
    "recoveryJob?.isActive == true",
    "recoverySlot.hasPending()",
    2
  ],
  [
    "        recoveryJob?.cancel()\n        recoveryJob = null",
    "        recoverySlot.cancelCurrent()",
    3
  ],
  [
    "        recoveryJob?.cancel()",
    "        recoverySlot.cancelCurrent()",
    2
  ],
  [
    "        recoveryJob = scope.launch {",
    "        val recovery = scope.launch(start = CoroutineStart.LAZY) {",
    2
  ],
  [
    "            recoveryJob = null\n            startTunnel(isMigration = true, forceFullRestart = fullRestart)\n        }",
    "            if (!recoverySlot.claim(checkNotNull(coroutineContext[Job]))) return@launch\n            coroutineContext.ensureActive()\n            startTunnel(isMigration = true, forceFullRestart = fullRestart)\n        }\n        recoverySlot.install(recovery)",
    1
  ],
  [
    "            recoveryJob = null\n            startTunnel(isMigration = true)\n        }",
    "            if (!recoverySlot.claim(checkNotNull(coroutineContext[Job]))) return@launch\n            coroutineContext.ensureActive()\n            startTunnel(isMigration = true)\n        }\n        recoverySlot.install(recovery)",
    1
  ]
]
for before, after, count in edits:
    assert source.count(before) == count, (before, source.count(before), count)
    source = source.replace(before, after)
assert "recoveryJob" not in source
assert "import kotlinx.coroutines.ensureActive" in source
target = p.parent / "RecoveryJobSlot.kt"
assert not target.exists(), target
helper = Path(__file__).with_name("RecoveryJobSlot.kt").read_text()
p.write_text(source)
target.write_text(helper)
print("OBHODUS_317_RECOVERY_SLOT_SOURCE PASS")
