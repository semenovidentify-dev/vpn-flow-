#!/usr/bin/env python3
"""348 proven queued cellular→Wi-Fi race: authoritative physical snapshot at
both marked start dispatch and service admission. Existing external VPN guard,
user arming, Wi-Fi parking and permission semantics unchanged. No polling."""
from pathlib import Path
import re,sys
ROOT=Path(sys.argv[1]).resolve()
BASE=ROOT/"sharedUI/src"
ANDROID=BASE/"androidMain/kotlin/org/olcbox/app/vpn"
def one(s,a,b):
    assert s.count(a)==1,(a[:160],s.count(a))
    return s.replace(a,b,1)

# Move the existing network read into a reusable companion, preserving the
# active-network-first and validated-WiFi fallback selection. A fresh read occurs
# only when an automatic start is about to be issued/admitted, never on a timer.
p=ANDROID/"SmartNetworkObserver334.kt"
s=p.read_text()
a=s.index("    private fun kind(caps: NetworkCapabilities?)")
b=s.index("\n    override fun close()",a)
old=s[a:b]
assert "cm.activeNetwork" in old and "NET_CAPABILITY_VALIDATED" in old and "TRANSPORT_CELLULAR" in old
s=s[:a]+'''    private fun snapshot(): SmartNetworkSnapshot = currentSnapshot(cm)

    companion object {
        /** One authoritative read; no callbacks registered and no new service. */
        fun currentSnapshot(context: Context): SmartNetworkSnapshot = try {
            currentSnapshot(context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager)
        } catch (_: RuntimeException) {
            SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, false)
        }

        private fun kind(caps: NetworkCapabilities?): SmartPhysicalNetwork {
            if (caps == null || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN))
                return SmartPhysicalNetwork.Unknown
            return when {
                caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> SmartPhysicalNetwork.Wifi
                caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> SmartPhysicalNetwork.Cellular
                else -> SmartPhysicalNetwork.Other
            }
        }

        @Suppress("DEPRECATION")
        private fun currentSnapshot(cm: ConnectivityManager): SmartNetworkSnapshot = try {
            val active = kind(cm.activeNetwork?.let { cm.getNetworkCapabilities(it) })
            val candidates = cm.allNetworks.mapNotNull { cm.getNetworkCapabilities(it) }
                .filter { it.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                    it.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) }
            SmartNetworkSnapshot(active,
                candidates.any { kind(it) == SmartPhysicalNetwork.Wifi &&
                    it.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) },
                candidates.any { kind(it) == SmartPhysicalNetwork.Cellular })
        } catch (_: RuntimeException) {
            SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, false)
        }
    }
''' +s[b:]
# Observer debounce remains event-only, unmodified.
assert s.count("handler.postDelayed(deliver, if (unlocked) 0L else 600L)")==1
p.write_text(s)

p=BASE/"commonMain/kotlin/org/olcbox/app/vpn/SmartConnection334.kt"
s=p.read_text()
s=one(s,'''    fun canAutoStart(armed: Boolean, requested: Boolean, visibleVpn: Boolean, state: SmartTunnelState): Boolean =
        armed && requested && !visibleVpn &&
            (state == SmartTunnelState.Down || state == SmartTunnelState.Failed)''','''    fun canAutoStart(armed: Boolean, requested: Boolean, visibleVpn: Boolean,
        state: SmartTunnelState, currentNetwork: SmartPhysicalNetwork): Boolean =
        armed && requested && !visibleVpn && currentNetwork == SmartPhysicalNetwork.Cellular &&
            (state == SmartTunnelState.Down || state == SmartTunnelState.Failed)''')
p.write_text(s)

p=ANDROID/"SmartConnectionService334.kt"
s=p.read_text()
s=one(s,'''        return SmartHandoff340.canAutoStart(armed.value, armRequested.value, otherVpnVisible340(context), state)''',
    '''        // A cellular callback may have queued the start just before Wi-Fi
        // became active. Do not rely on the 600ms debounced observer state.
        if (!armed.value || !armRequested.value ||
            (state != SmartTunnelState.Down && state != SmartTunnelState.Failed)) return false
        val currentNetwork = SmartNetworkObserver334.currentSnapshot(context).selected()
        return SmartHandoff340.canAutoStart(armed.value, armRequested.value,
            otherVpnVisible340(context), state, currentNetwork)''')
assert s.count("AutomationControl.vpnAllowed(")==1
assert "AutomationControl.vpnAllowed(" not in s[s.index("private fun reconcile()"):]
assert "if (!automaticStartAllowed340(context)) return false" in s
p.write_text(s)
service=(ANDROID/"service/OlcboxVpnService.kt").read_text()
assert "startIntent.getBooleanExtra(SmartConnectionControl334.EXTRA_AUTO_START_340, false)" in service
assert "!SmartConnectionControl334.automaticStartAllowed340(this)" in service
assert "override fun onRevoke() {\n        SmartConnectionControl334.disarm(this)" in service

p=BASE/"commonTest/kotlin/org/olcbox/app/vpn/SmartConnection334Test.kt"
s=p.read_text()
s,n=re.subn(r"(SmartHandoff340\.canAutoStart\([^)\n]+)\)",r"\1, SmartPhysicalNetwork.Cellular)",s)
assert n>=8,n
anchor="    @Test fun wifiParksAnActiveOrConnectingTunnel() {"
s=one(s,anchor,'''    @Test fun queuedCellularStartRecheckedAgainstCurrentNetwork348() {
        val queued = SmartNetworkSnapshot(SmartPhysicalNetwork.Cellular, false, true)
        val wifi = SmartNetworkSnapshot(SmartPhysicalNetwork.Wifi, true, true)
        val vpnOverWifi = SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, true, true)
        fun admit(net: SmartNetworkSnapshot, foreign: Boolean = false) =
            SmartHandoff340.canAutoStart(true, true, foreign, SmartTunnelState.Down, net.selected())
        assertTrue(admit(queued))
        assertFalse(admit(wifi))
        assertFalse(admit(vpnOverWifi))
        assertFalse(admit(SmartNetworkSnapshot(SmartPhysicalNetwork.Other, false, true)))
        assertFalse(admit(SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, false)))
        assertFalse(admit(queued, foreign = true))
        // Preserve the established cellular fallback if no physical active
        // network is exposed, validated Wi-Fi is absent and cellular exists.
        assertTrue(admit(SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, true)))
    }
''' +anchor)
p.write_text(s)
print("OBHODUS_348_AUTHORITATIVE_LTE_HANDOFF_SOURCE PASS")
