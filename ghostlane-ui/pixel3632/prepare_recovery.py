"""Install only over the exact 331 Android VPN service."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pixel3629.prepare_power_journal import SERVICE, one

PREVIOUS = "af433dcd5c823cfd7d950814d228e3cb785d13612058a7b96b16cbbfd5798e04"


def apply(root):
    path = root / SERVICE
    if hashlib.sha256(path.read_bytes()).hexdigest() != PREVIOUS:
        raise ValueError("Expected effective 331 VPN service")
    old = path.read_text()
    s = one(old, "    private var networkLossJob: Job?", "    @Volatile private var networkLossJob: Job?")
    s = one(s, '            addLog("Network lost")',
            '            addLog("Network lost selected=${network == currentNetwork} t_ms=${android.os.SystemClock.elapsedRealtime()}")')
    s = one(s, '            addLog("Network $reason: ${getNetName(upstream)}")\n\n            when',
            '            addLog("Network $reason: ${getNetName(upstream)} t_ms=${android.os.SystemClock.elapsedRealtime()}")\n\n            when')
    s = one(s, """                val upstream = findActiveUpstreamNetwork()
                if (!stillCurrent()) return@launch
                if (upstream == null) {""", """                val upstream = watchdogUpstream332(
                    { findActiveUpstreamNetwork() }, ::stillCurrent, { networkLossJob }, NETWORK_LOSS_GRACE_MS
                )
                if (!stillCurrent()) return@launch
                if (upstream == null) {""")
    s = one(s, """            if (delayMs > 0L) delay(delayMs)
            if (generation != recoveryGeneration) return@launch""", """            val ready = recoveryReady332(
                delayMs, { networkLossJob }, { isActive && generation == recoveryGeneration }, NETWORK_LOSS_GRACE_MS
            )
            if (!ready) return@launch""")
    s = one(s, '            addLog("$reason; reconnecting transport")',
            '            addLog("$reason; reconnecting transport t_ms=${android.os.SystemClock.elapsedRealtime()}")')
    s += "\n" + (HERE / "Recovery332.kt").read_text()
    for marker in ("startTunnel(", "scheduleTransportRetry(", "requestTransportRecovery(",
                   "networkLossJob?.cancel()", "delay(", "refreshWakeLock(", "scope.launch"):
        assert old.count(marker) == s.count(marker), marker
    assert s.count("delayMs = NETWORK_STABILITY_GRACE_MS") == 3
    path.write_text(s)
    print("OBHODUS_332_ANDROID_SOURCE PASS")


if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <effective 331 app>, assertions enabled")
    apply(Path(sys.argv[1]).resolve())
