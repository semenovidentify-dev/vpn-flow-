#!/usr/bin/env python3
"""318 candidate: reuse the network-transport snapshot already read during handoff."""
from pathlib import Path
import re
import sys
if sys.flags.optimize:
    raise SystemExit("318 requires assertions")
p = Path(sys.argv[1]) / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
s = p.read_text()
assert s.count("UpstreamNetworkSelector.selectBest(connectivityManager.allNetworks, excluded)") == 1
assert len(re.findall(r"\bisValidatedUpstream\b", s)) == 1
assert len(re.findall(r"\bupdateUnderlyingNetwork\(", s)) == 14
edits = [
    ("    private fun NetworkCapabilities.isValidatedUpstream(): Boolean {\n        return isUsableUpstream() &&\n            hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)\n    }\n\n", ""),
    ("            val nextTransport = upstream.transportOrNull()\n            updateUnderlyingNetwork(upstream)", "            val nextTransport = upstream.transportOrNull()\n            updateUnderlyingNetwork(upstream, nextTransport)"),
    ("                    val nextTransport = upstream.transportOrNull()\n                    updateUnderlyingNetwork(upstream)", "                    val nextTransport = upstream.transportOrNull()\n                    updateUnderlyingNetwork(upstream, nextTransport)"),
    ("    private fun updateUnderlyingNetwork(network: Network?) {\n        currentNetwork = network\n        currentNetworkTransport = network?.transportOrNull()", "    private fun updateUnderlyingNetwork(\n        network: Network?,\n        transport: UpstreamTransport? = network?.transportOrNull()\n    ) {\n        currentNetwork = network\n        currentNetworkTransport = transport"),
]
for old, new in edits:
    assert s.count(old) == 1, old[:100]
    s = s.replace(old, new, 1)
assert "isValidatedUpstream" not in s
assert s.count("updateUnderlyingNetwork(upstream, nextTransport)") == 2
assert len(re.findall(r"\bupdateUnderlyingNetwork\(", s)) == 14
assert "setUnderlyingNetworks(if (network != null) arrayOf(network) else null)" in s
assert "if (network != null) engine.underlyingNetworkChanged(network)" in s
p.write_text(s)
print("OBHODUS_318_NETWORK_SNAPSHOT_SOURCE PASS")
