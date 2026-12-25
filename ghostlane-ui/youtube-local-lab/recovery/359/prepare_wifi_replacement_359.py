#!/usr/bin/env python3
"""Treat a different Android Network handle as a real network replacement.
Same-handle capabilities retain the existing retry/backoff behavior.
No new timer, probe, provider change, or shortcut around verification."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
# The caller already returns for currentNetwork == upstream. The previous
# Wifi/Wifi check therefore skipped *different* Network handles, even though
# the RTC backend binds to a specific Android Network and cannot reset in place.
once('''            val previousTransport = currentNetworkTransport
            val nextTransport = upstream.transportOrNull()
            updateUnderlyingNetwork(upstream)''','''            // The same handle was handled above. A different Wi-Fi handle is
            // a new upstream too, even if its transport type did not change.
            updateUnderlyingNetwork(upstream)''')
once('''                    if (isBenignWifiRefresh(previousTransport, nextTransport)) {
                        addLog("Keeping transport on refreshed Wi-Fi network")
                    } else if (engine.networkChanged()) {''','''                    if (engine.networkChanged()) {''')
once('''                    val previousTransport = currentNetworkTransport
                    val nextTransport = upstream.transportOrNull()
                    updateUnderlyingNetwork(upstream)
                    if (isBenignWifiRefresh(previousTransport, nextTransport)) {
                        addLog("Watchdog: refreshed Wi-Fi upstream")
                        stallTracker.missingSample()
                        continue
                    }''','''                    // Different handle: an old RTC socket remains bound to
                    // the retired network even if both handles represent Wi-Fi.
                    updateUnderlyingNetwork(upstream)''')
once('''    private fun isBenignWifiRefresh(
        previousTransport: UpstreamTransport?,
        nextTransport: UpstreamTransport?
    ): Boolean {
        return previousTransport == UpstreamTransport.Wifi &&
            nextTransport == UpstreamTransport.Wifi
    }

''','')
assert 'if (currentNetwork == upstream) {' in s
assert 'if (currentNetwork != upstream) {' in s
assert 'reason = "Upstream network changed"' in s
assert 'delayMs = NETWORK_STABILITY_GRACE_MS' in s
assert 'isBenignWifiRefresh' not in s
p.write_text(s)
print('OBHODUS_359_WIFI_REPLACEMENT_SOURCE_PASS')
