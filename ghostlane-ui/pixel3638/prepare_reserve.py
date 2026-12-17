"""Apply the carrier delta from Ghostlane v1.0.521 over the audited 337 UI."""
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
def one(path, target, replacement):
    text = path.read_text()
    if text.count(target) != 1:
        raise SystemExit(f"Unexpected {path.name} anchor: {target[:70]}")
    path.write_text(text.replace(target, replacement, 1))

patch = json.loads((here / "upstream.json").read_text())
subprocess.run(["git", "apply", "--whitespace=error", "-"], cwd=root, input=patch, text=True, check=True)
for source, file in [
    ("commonMain", "ReservePlan338.kt"),
    ("androidMain", "ReserveSettings338.kt"),
    ("commonTest", "ReservePlan338Test.kt")
]:
    target = root / "sharedUI/src" / source / "kotlin/org/olcbox/app/vpn" / file
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise SystemExit("Unexpected reserve source")
    target.write_bytes((here / file).read_bytes())
android = root / 'sharedUI/src/androidMain/kotlin/org/olcbox/app'
anchor = "    if (locations.isEmpty()) Column("
one(android / "ui/activities/AndroidMainScreen.kt", anchor, """    selected?.config?.let { primary ->
        org.olcbox.app.vpn.ReserveCard338(primary, enabled && !importing)
    }
""" + anchor)
one(android / "vpn/service/OlcboxVpnService.kt",
    "            return engine.start(location, upstream, requestedGeneration, setErrorOnFailure)",
    """            val planner = org.olcbox.app.vpn.ReservePlan338
            if (!planner.eligible(location)) {
                return engine.start(location, upstream, requestedGeneration, setErrorOnFailure)
            }
            val backups = org.olcbox.app.vpn.ReserveSettings338(this, location)
            val mobile = connectivityManager.getNetworkCapabilities(upstream)
                ?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true
            val plan = planner.order(location, backups.rooms(), backups.mode, mobile)
            val ready = planner.start(plan, { requestedGeneration == generation }) { next, last ->
                coroutineContext.ensureActive()
                OlcboxVpnState.activeLocation = next
                addLog("RTC provider=" + next.bypassProvider)
                engine.start(next, upstream, requestedGeneration, last && setErrorOnFailure)
            }
            if (!ready && requestedGeneration == generation) OlcboxVpnState.activeLocation = location
            return ready""")
print("OBHODUS_338_RESERVE_SOURCE PASS")
