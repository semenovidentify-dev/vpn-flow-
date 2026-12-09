#!/usr/bin/env python3
"""312 post-311 overlay: focused Android presentation and startup preparation."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root = Path(sys.argv[1])
pending = {}
for name, old, new in [
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt", "    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {\n        Icon(ObhodusPdfIcons.Check, null, modifier = Modifier.size(24.dp), tint = MaterialTheme.colorScheme.onSurface)\n        Spacer(Modifier.width(16.dp))\n        Text(stringResource(Res.string.split_no_list_needed) + \" · \" + stringResource(Res.string.split_same_route),\n            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)\n    }", "    Text(stringResource(Res.string.split_no_list_needed) + \" · \" + stringResource(Res.string.split_same_route),\n        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),\n        style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt", "listOf(RoutingMode.Global, RoutingMode.BypassRussia, RoutingMode.BlockedOnly)", "listOf(RoutingMode.Global, RoutingMode.BypassRussia)"),
    ("androidApp/src/main/res/drawable/vpnflow_qs_tile.xml", "android:scaleX=\"1.15\" android:scaleY=\"1.15\" android:translateX=\"-24\" android:translateY=\"-14\"", "android:scaleX=\"1.23\" android:scaleY=\"1.23\" android:translateX=\"-36.8\" android:translateY=\"-27\""),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt", "        val config = location.normalized()\n        resetRtcHealthState()", "        val startupAt = SystemClock.elapsedRealtime()\n        val config = location.normalized()\n        resetRtcHealthState()"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt", "        val directRules = OlcrtcDirectRules.forRouting(routingFor(upstream))", "        val rulesAt = SystemClock.elapsedRealtime()\n        val directRules = OlcrtcDirectRules.forRouting(routingFor(upstream))\n        val rulesMs = SystemClock.elapsedRealtime() - rulesAt"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt", "        val keeper = startRustRoomKeeper(backend, config)\n        backend.startOlc(", "        val keeper = startRustRoomKeeper(backend, config)\n        val engineAt = SystemClock.elapsedRealtime()\n        backend.startOlc("),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt", "        if (requestedGeneration != generation) error(\"olcRTC start superseded\")\n        addLog(\"olcRTC (Rust core) ready on $socksListenHost:$port\")", "        if (requestedGeneration != generation) error(\"olcRTC start superseded\")\n        val finishedAt = SystemClock.elapsedRealtime()\n        addLog(\"olcRTC startup ms: preparation=${engineAt - startupAt} rules=$rulesMs engine=${finishedAt - engineAt} total=${finishedAt - startupAt}\")\n        addLog(\"olcRTC (Rust core) ready on $socksListenHost:$port\")"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/net/OlcrtcDirectRules.kt", "        return (\n            XrayConfig.PRIVATE_RANGES + engineLines(custom.direct) +\n                lists.domains.filter { engineTakes(it) && !carved(it) } + lists.cidrs\n            ).joinToString(\"\\n\", postfix = \"\\n\")", "        return buildString {\n            XrayConfig.PRIVATE_RANGES.forEach { append(it).append('\\n') }\n            engineLines(custom.direct).forEach { append(it).append('\\n') }\n            lists.domains.forEach { rule ->\n                if (engineTakes(rule) && (tunnel.isEmpty() || !carved(rule))) append(rule).append('\\n')\n            }\n            lists.cidrs.forEach { append(it).append('\\n') }\n        }"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/net/OlcrtcDirectRulesTest.kt", "    @Test fun globalIsNoRules() {", "    @Test fun defaultBypassTextMatchesOriginalListOrder() = runTest {\n        val lists = XrayGeodata.lists()\n        assertEquals(OlcrtcDirectRules.text(lists),\n            OlcrtcDirectRules.text(lists, CustomRules.NONE))\n        val mixed = XrayGeodata.Lists(listOf(\"domain:a.ru\", \"keyword:x\", \"full:b.ru\"),\n            listOf(\"1.2.3.0/24\"))\n        assertEquals(OlcrtcDirectRules.text(mixed), OlcrtcDirectRules.text(mixed, CustomRules.NONE))\n    }\n\n    @Test fun globalIsNoRules() {"),
]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected 312 app anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
p = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
s = p.read_text()
old, new = "listOf(RoutingMode.Global, RoutingMode.BypassRussia, RoutingMode.BlockedOnly)", "listOf(RoutingMode.Global, RoutingMode.BypassRussia)"
assert s.count(old) == 2, "Unexpected offered/selected routing list count"
pending[p] = s.replace(old, new)

ET.fromstring(pending[root / "androidApp/src/main/res/drawable/vpnflow_qs_tile.xml"])
for p, s in pending.items():
    p.write_text(s)
print("OBHODUS_312_POLISH PASS")
