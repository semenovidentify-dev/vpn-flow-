#!/usr/bin/env python3
"""Apply ONLY the 316 app delta on an already prepared, disposable 315 tree.
No network, build, server change or release trigger. Fail closed on scope.
"""
from pathlib import Path
import ast
import hashlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
if sys.flags.optimize:
    raise SystemExit("316 requires assertions")
base = Path(__file__).resolve().parent
steps = ("pixel3594/prepare_clean_settings_motion.py",
         "pixel3595/prepare_recovery_evidence.py",
         "pixel3596/prepare_network_loss_guard.py",
         "pixel3597/prepare_lost_upstream_selection.py",
         "pixel3598/prepare_rtc_event_generation.py")
ui = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
service = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
tracker = "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/service/TunStallTracker.kt"
test = "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/service/TunStallTrackerTest.kt"
selector = "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt"
selector_test = "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt"
allowed = {android + "AndroidAppSettingsSheets.kt",
           ui + "components/RoutingSettingsScreen.kt",
           ui + "components/kit/PkSheet.kt",
           ui + "features/home/HomeScreenContent.kt",
           service, tracker, test, selector, selector_test,
           "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt",
           "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/EngineSession.kt"}
names = ("pixel3595SmallSamplesBreakStreakAndDoNotProbe",
         "pixel3595FailedLivenessBreaksStreak",
         "pixel3595MissingReadDiscardsBaselineAndStreak",
         "pixel3597LostNetworkNeverWinsFallbackSelection",
         "pixel3597FallbackRetainsOriginalPriorityAndTieOrder")
entries = [(name, hashlib.sha256((base/name).read_bytes()).hexdigest())
           for name in (Path(__file__).name, *steps)]
digest = hashlib.sha256("".join(name+"\0"+sha+"\n" for name,sha in entries).encode()).hexdigest()
if sys.argv[1:] == ["--manifest-app"]:
    print("OBHODUS_316_MANIFEST app", digest)
    for name, sha in entries:
        print(sha, name)
    raise SystemExit(0)
if sys.argv[1:] == ["--app-test-names"]:
    print("\n".join(names))
    raise SystemExit(0)
if len(sys.argv) == 3 and sys.argv[1] == "verify-tests":
    reports = Path(sys.argv[2])
    passed = set()
    for report in reports.glob("TEST-*.xml"):
        for case in ET.parse(report).iter("testcase"):
            name = case.get("name", "").split("(")[0].split("[")[0]
            if name in names:
                assert all(case.find(tag) is None for tag in ("failure","error","skipped")), case.attrib
                passed.add(name)
    assert set(names) <= passed, sorted(set(names)-passed)
    print("OBHODUS_316_KOTLIN_TESTS PASS")
    raise SystemExit(0)
if len(sys.argv) != 3 or sys.argv[1] != "app":
    raise SystemExit("Expected app <prepared-315-tree>, verify-tests <jvmTest-report-dir>, or manifest")
root = Path(sys.argv[2]).resolve()
def snap():
    names = subprocess.check_output(["git","-C",str(root),"ls-files","-z","--cached","--others","--exclude-standard"]).decode().split("\0")
    return {name: hashlib.sha256((root/name).read_bytes()).digest()
            for name in set(names) if name and (root/name).is_file()}
def read(path):
    return (root/path).read_text()
assert "stringResource(Res.string.obhodus_pdf_parameters)" in read(android+"AndroidAppSettingsSheets.kt"), "requires 315 app overlay"
before = snap()
for name in steps:
    ast.parse((base/name).read_text(), filename=name)
    subprocess.run([sys.executable,str(base/name),str(root)],check=True)
after = snap()
changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
assert changed == allowed, (sorted(changed-allowed), sorted(allowed-changed))
sheet = read(android+"AndroidAppSettingsSheets.kt")
assert "stringResource(Res.string.obhodus_pdf_parameters)" not in sheet
assert "HorizontalDivider(" not in sheet and "HorizontalDivider(" not in read(ui+"components/RoutingSettingsScreen.kt")
assert "PkRowDivider(" not in read(ui+"components/kit/PkSheet.kt")
assert sheet.count("Modifier.size(40.dp).alpha(alpha)") == 1
assert "Spacer(Modifier.width(12.dp))" in sheet
assert "ObhodusChoiceIndicator(selected = selected, enabled = enabled)" in sheet
assert ".padding(start = 20.dp, end = 20.dp, bottom = 52.dp)" in sheet
home = read(ui+"features/home/HomeScreenContent.kt")
start = home.index("private fun FlowPowerButton(")
power = home[start:home.index("\n}",start)]
assert power.count("animationSpec = tween(220))") == 3
assert "labelAlpha.animateTo(0f, tween(60))" in power
assert "labelAlpha.animateTo(1f, tween(120))" in power
assert "clearAndSetSemantics { contentDescription = label }" in power
s = read(service)
start = s.index("private fun startWatchdog()")
watchdog = s[start:s.index("\n    }\n",start)]
assert watchdog.count("isActiveTransportRunning()") == 1
assert s.count("generation != lossGeneration || network != currentNetwork") == 2
assert "private const val NETWORK_LOSS_GRACE_MS = 2_500L" in s
assert "private const val WATCHDOG_INTERVAL_MS = 15_000L" in s
assert s.count('Log.i("VPNFlowRecovery",') == 1
assert s.count("findActiveUpstreamNetwork(excluded = network)") == 1
assert s.count('applySelectedUpstream(upstream, "Fallback")') == 1
assert 'handleNetworkChange(upstream, "Fallback")' not in s
assert "@Volatile private var generation = 0L" in s
assert "requestTransportRecovery(reason, fullRestart, expectedGeneration = expectedGeneration)" in s
rtc_engine = read("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt")
assert "if (requestedGeneration != generation || rustRoomKeeper !== keeper) return@phaseLog" in rtc_engine
assert "nativePhase.matchEntire(line.substring(20))" in rtc_engine
assert rtc_engine.index("if (requestedGeneration != generation || rustRoomKeeper !== keeper) return@phaseLog") < rtc_engine.index("nativePhase.matchEntire(line.substring(20))")
assert "if (rustRoomKeeper === keeper) handleRtcLine(line, requestedGeneration)" in rtc_engine
for name in names:
    source = selector_test if name.startswith("pixel3597") else test
    assert read(source).count("fun "+name+"(") == 1, name
for name in changed:
    imports = re.findall(r"(?m)^import (.*)$",read(name))
    assert len(imports)==len(set(imports)), name
subprocess.run(["git","-C",str(root),"diff","--check"],check=True)
print("OBHODUS_316_SOURCE_PREFLIGHT app PASS",digest)
