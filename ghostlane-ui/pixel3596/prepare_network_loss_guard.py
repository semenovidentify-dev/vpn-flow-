#!/usr/bin/env python3
"""316: stale delayed network callbacks must not restart a replacement session."""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("316 requires assertions")
p = Path(sys.argv[1]) / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
s = p.read_text()
edits = [
    ("            networkLossJob?.cancel()\n            networkLossJob = scope.launch {\n                delay(NETWORK_LOSS_GRACE_MS)\n                if (network != currentNetwork) return@launch\n\n                val upstream = findActiveUpstreamNetwork()\n                if (upstream != null) {", "            networkLossJob?.cancel()\n            val lossGeneration = generation\n            networkLossJob = scope.launch {\n                delay(NETWORK_LOSS_GRACE_MS)\n                if (!isActive || generation != lossGeneration || network != currentNetwork) return@launch\n\n                val upstream = findActiveUpstreamNetwork()\n                // A stop/start or network replacement during selection must\n                // not let the old loss callback affect the new session.\n                if (!isActive || generation != lossGeneration || network != currentNetwork) return@launch\n                if (upstream != null) {"),
    ("            if (!caps.isUsableUpstream()) return\n            networkLossJob?.cancel()\n\n            val upstream = findActiveUpstreamNetwork() ?: return", "            if (!caps.isUsableUpstream()) return\n\n            // A callback alone is not proof that a usable fallback was\n            // selected. Preserve the pending loss check until selection succeeds.\n            val upstream = findActiveUpstreamNetwork() ?: return\n            networkLossJob?.cancel()"),
    ("                \"core transport stopped\", \"olcRTC stopped\" -> \"local_transport\"\n                else -> \"other\"", "                \"core transport stopped\", \"olcRTC stopped\" -> \"local_transport\"\n                \"RTC failed\", \"RTC closed\", \"RTC network path is closed\" -> \"rtc\"\n                else -> \"other\""),
]
for old, new in edits:
    assert s.count(old) == 1, old[:100]
    s = s.replace(old, new, 1)
assert s.count("generation != lossGeneration || network != currentNetwork") == 2
assert s.count('Log.i("VPNFlowRecovery",') == 1
assert "private const val NETWORK_LOSS_GRACE_MS = 2_500L" in s
p.write_text(s)
print("OBHODUS_316_NETWORK_LOSS_SOURCE PASS")
