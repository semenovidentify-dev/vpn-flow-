#!/usr/bin/env python3
"""340 release UI: narrow presentation-only routing overlay and real importer test."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()

def one(text, old, new):
    assert text.count(old) == 1, (old[:120], text.count(old))
    return text.replace(old, new, 1)

def add_import(text, name):
    if "import " + name + "\n" not in text:
        i = text.index("\nimport ")
        return text[:i + 1] + "import " + name + "\n" + text[i + 1:]
    return text

def change_fn(text, signature, edit):
    start = text.index(signature)
    end = text.index("\n}", start) + 2
    return text[:start] + edit(text[start:end]) + text[end:]

def strip_card_border(part):
    part, n = re.subn(r"(?m)^\s*border = BorderStroke\(1\.dp, MaterialTheme\.colorScheme\.outlineVariant\),?\n", "", part)
    assert n <= 1, n
    assert n or all(l.strip().rstrip(',') == 'border = null' or l.strip().startswith('border = BorderStroke(2.dp,') for l in part.splitlines() if 'border =' in l), [l for l in part.splitlines() if 'border =' in l]
    return part

def rules(part):
    part = strip_card_border(part)
    part = one(part, "Modifier.padding(12.dp)", "Modifier.padding(16.dp)")
    part = one(part, "OutlinedTextField(", "androidx.compose.material3.TextField(")
    part = one(part, "                singleLine = true,\n                shape = RoundedCornerShape(8.dp),",
               """                singleLine = true,
                shape = RoundedCornerShape(12.dp),
                colors = androidx.compose.material3.TextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                    disabledContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                    errorContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                    focusedIndicatorColor = Color.Transparent,
                    unfocusedIndicatorColor = Color.Transparent,
                    disabledIndicatorColor = Color.Transparent,
                    errorIndicatorColor = Color.Transparent,
                ),""")
    part, n = re.subn(r"(?m)^\s*Text\(stringResource\(Res.string.obhodus_pdf_rule_hint\),[^\n]*\n", "", part)
    assert n == 1, n
    assert part.count("OutlinedButton(") == 2
    part = part.replace("OutlinedButton(", "Button(")
    part, n = re.subn(r"(?m)^\s*border = BorderStroke\(2\.dp,[^\n]*\n", "", part)
    assert n == 2, n
    old = "colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .65f)),"
    new = """colors = ButtonDefaults.buttonColors(
                        containerColor = ObhodusLime, contentColor = ObhodusInk,
                        disabledContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                        disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .75f),
                    ),"""
    assert part.count(old) == 2
    part = part.replace(old, new)
    assert part.count("onClick = { add(toTunnel =") == 2
    assert "RoutingRule.parse(input)" in part
    assert "settings.withTunnelRule(rule)" in part and "settings.withDirectRule(rule)" in part
    assert part.count("enabled = enabled && input.isNotBlank()") == 2
    return part

route = root / "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt"
s = route.read_text()
before = s
s = add_import(s, "org.olcbox.app.ui.theme.ObhodusLime")
s = add_import(s, "org.olcbox.app.ui.theme.ObhodusInk")
s = add_import(s, "org.olcbox.app.ui.theme.obhodusControlAccent")
s = change_fn(s, "fun RoutingSettingsScreen(", strip_card_border)
try:
    s = change_fn(s, "private fun CustomRulesCard(", rules)
    s = change_fn(s, "private fun RoutingChoiceRow(", lambda p: one(p, "selectedColor = scheme.onSurface", "selectedColor = obhodusControlAccent()"))
except AssertionError:
    for sig in ("private fun CustomRulesCard(", "private fun RoutingChoiceRow("):
        start = before.index(sig)
        print(before[start:before.index("\n}", start)+2])
    raise
assert s.count("onChanged(settings.copy(mode = mode))") == before.count("onChanged(settings.copy(mode = mode))") == 1
assert s.count("settings.withoutRule(it)") == before.count("settings.withoutRule(it)")
assert "CustomRulesCard(settings = settings" in s and "ProviderRoutingCardView(" in s
route.write_text(s)

# Keep the routing semantics and one reconnect notice at the mode picker;
# remove only duplicate wording. Subnet support is stated once in the field.
strings = root / "sharedUI/src/commonMain/composeResources"
changes = {
    "values-ru": {
        "routing_rules_note": "Свои правила приоритетны. «Через VPN» отменяет исключение из туннеля.",
        "routing_rules_add_hint": "Домен, IP или подсеть",
        "routing_lists_note": "Списки работают без сети.",
        "routing_blocked_note": "Re:filter включает общие IP-адреса. В olcRTC режим не ограничивает трафик.",
    },
    "values": {
        "routing_rules_note": "Your rules take priority. Via VPN overrides a direct exception.",
        "routing_rules_add_hint": "Domain, IP or subnet",
        "routing_lists_note": "Lists work offline.",
        "routing_blocked_note": "Re:filter includes shared IP addresses. In olcRTC this mode does not restrict traffic.",
    }
}
for locale, edits in changes.items():
    p = strings / locale / "strings.xml"
    s = p.read_text()
    for name, value in edits.items():
        s, n = re.subn(r'(<string name="' + name + r'">)[^<]*(</string>)', lambda m: m[1]+value+m[2], s)
        assert n == 1, (name, locale, n)
    p.write_text(s)

test = root / "sharedUI/src/commonTest/kotlin/org/olcbox/app/data/datasource/LocationsRepositoryImplTest.kt"
s = test.read_text()
s = one(s, "class LocationsRepositoryImplTest {\n", """class LocationsRepositoryImplTest {
    @Test
    fun importsManagerKtalkFullRoomUri340() = runTest {
        val source = FakeLocationsDataSource()
        val key = "a".repeat(64)
        val room = "https://fixture.ktalk.ru/test-room"
        val input = "olcrtc://ktalk?datachannel@$room#$key"
        LocationsRepositoryImpl(source).importText(input)
        val imported = source.stored
        assertNotNull(imported)
        val location = imported.locations.single().location
        assertEquals(LocationConfig.PROVIDER_KTALK, location.bypassProvider)
        assertEquals(LocationConfig.TRANSPORT_DATACHANNEL, location.transport)
        assertEquals(room, location.id)
        assertEquals(key, location.key)
    }

""")
test.write_text(s)
print("OBHODUS_340_UI_SOURCE PASS")

# Auto starts are explicitly marked, then rechecked in the actual Android
# VPN service. This closes the queued ACTION_START race after onRevoke.
service = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
s = service.read_text()
assert "override fun onRevoke() {\n        SmartConnectionControl334.disarm(this)" in s
s = one(s, "            OlcboxVpnActions.ACTION_START_VPN -> Unit", """            OlcboxVpnActions.ACTION_START_VPN -> {
                if (startIntent.getBooleanExtra(SmartConnectionControl334.EXTRA_AUTO_START_340, false) &&
                    !SmartConnectionControl334.automaticStartAllowed340(this)) {
                    addLog("Smart connection: automatic start suppressed")
                    if (!shouldRestartForStartCommand()) stopSelf(startId)
                    return START_NOT_STICKY
                }
            }""")
service.write_text(s)
controller = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/SmartConnectionService334.kt"
s = controller.read_text()
assert s.count("AutomationControl.vpnAllowed(") == 1
assert "AutomationControl.vpnAllowed(" not in s[s.index("private fun reconcile()"):]
assert "SmartConnectionControl334.startAutomatic340(this)" in s
assert "SmartConnectionControl334.requested()" in s
print("OBHODUS_340_SMART_HANDOFF_SOURCE PASS")
