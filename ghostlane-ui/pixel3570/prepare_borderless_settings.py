#!/usr/bin/env python3
"""313 post-3568: borderless filled settings surfaces, consistent inset list geometry.
Keep action outlines, text fields, radio/check/switch state, and stamp unchanged.
"""
from pathlib import Path
import re
import sys
root = Path(sys.argv[1])
ui = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
pending = {}
counts = {}
def read(name):
    return pending.get(name, (root/name).read_text())
def set_(name, s):
    pending[name] = s
def exact(s, old, new, n=1):
    assert s.count(old) == n, (old[:120], s.count(old), n)
    return s.replace(old, new)
def fn_span(s, name):
    hits = list(re.finditer(r"(?m)^(?:(?:private|internal|public) )?fun " + re.escape(name) + r"\(", s))
    assert len(hits) == 1, (name, len(hits))
    start = hits[0].start()
    end = re.search(r"(?m)^}\s*$", s[start:]).end() + start
    return start, end
def change_fn(s, name, change):
    start, end = fn_span(s, name)
    return s[:start] + change(s[start:end]) + s[end:]
def neutral_surfaces(s):
    # Only the exact neutral one-dp Surface border argument. Not input
    # outlines, buttons, focus rings, state-dependent or coloured borders.
    return s.replace("border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)", "border = null")
def neutral_modifier(s, color, radius):
    modifier = ".border(1.dp, " + color + ", RoundedCornerShape(" + radius + ".dp))"
    # A standalone modifier line must not leave indentation-only whitespace.
    s = re.sub(r"(?m)^[ \t]+" + re.escape(modifier) + r"[ \t]*\n", "", s)
    return s.replace(modifier, "")
name = android + "AndroidMainScreen.kt"
s = read(name)
s = change_fn(s, "ObhodusSettingsServers", lambda t: exact(t, ".background(scheme.surfaceContainerLow).border(1.dp, scheme.outlineVariant, RoundedCornerShape(20.dp))", ".background(scheme.surfaceContainerLow)", 2))
assert "shape = androidx.compose.foundation.shape.CircleShape" in s
assert "BorderStroke(2.dp, scheme.onSurface.copy(alpha = if (enabled) 1f else .38f))" in s
set_(name, s)
name = android + "AndroidAppSettingsSheets.kt"
s = read(name)
s = exact(s, "            Spacer(Modifier.height(16.dp))\n            Text(stringResource(Res.string.obhodus_pdf_parameters), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 6.dp))\n            val shape = RoundedCornerShape(20.dp)", "            Spacer(Modifier.height(24.dp))\n            val shape = RoundedCornerShape(20.dp)")
s = exact(s, "Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 6.dp))", "Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))")
s = exact(s, ".clip(shape).border(1.dp, scheme.outlineVariant, shape)", ".clip(shape)")
s = exact(s, ".clip(shape).border(1.dp, MaterialTheme.colorScheme.outlineVariant, shape)", ".clip(shape)")
# Root group: inset the three separators to the shared text start at 56dp.
start = s.index("                PdfSettingsRow(stringResource(Res.string.settings_routing)")
end = s.index("            val systemVpnMode by", start)
part = s[start:end]
part = exact(part, "HorizontalDivider(color = scheme.outlineVariant)", "HorizontalDivider(modifier = Modifier.padding(start = 56.dp), color = scheme.outlineVariant)", 3)
assert part.count("PdfSettingsRow(") == 4
s = s[:start] + part + s[end:]
def split(t):
    t = exact(t, "HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)", "HorizontalDivider(modifier = Modifier.padding(start = 56.dp), color = MaterialTheme.colorScheme.outlineVariant)")
    assert "onModeSelected(mode)" in t
    return t
s = change_fn(s, "SplitTunnelingSettingsContent", split)
s = neutral_modifier(s, "scheme.outlineVariant", "20")
s = neutral_surfaces(s)
# Remove any leftover import of the deleted header; its resource key
# remains for compatibility with the earlier generator.
if s.count("obhodus_pdf_parameters") == 1:
    s = re.sub(r"(?m)^import [^\n]*\.obhodus_pdf_parameters\n", "", s)
assert "stringResource(Res.string.obhodus_pdf_parameters)" not in s
assert ".padding(start = 12.dp, end = 16.dp, top = 12.dp, bottom = 12.dp).heightIn(min = 40.dp)" in s
assert "Modifier.size(32.dp).alpha(alpha)" in s
assert "ObhodusStamp()" in s
set_(name, s)
name = ui + "components/RoutingSettingsScreen.kt"
s = read(name)
assert s.count("border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)") >= 3
s = neutral_surfaces(s)
s = exact(s, "HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)", "HorizontalDivider(modifier = Modifier.padding(start = 56.dp), color = MaterialTheme.colorScheme.outlineVariant)")
assert "onChanged(settings.copy(mode = mode))" in s
assert "RoutingRule.parse(input)" in s
assert s.count("shape = androidx.compose.foundation.shape.CircleShape") == 2
assert "singleLine = true,\n                shape = RoundedCornerShape(8.dp)," in s
assert s.count("border = BorderStroke(2.dp, if (enabled && input.isNotBlank())") == 2
set_(name, s)
# Shared passive containers: cover other settings, consent and import
# panels. Scope modifier removal to known composables; never globally
# recolour outlineVariant or remove state/focus outlines.
for rel, funcs in [
    ("components/kit/Pk.kt", ["PkCard", "PkCardSunken"]),
    ("components/kit/PkSheet.kt", ["PkSettingsCard"]),
    ("components/kit/PkChrome.kt", ["PkStatusStrip"]),
    ("components/VpnDisclosureScreen.kt", ["VpnDisclosureBody"]),
    ("features/home/components/LocationSelection.kt", ["PkEmptyBoardNote"]),
    ("features/home/components/AddConfigurationSheet.kt", ["PkSheetActionRow"]),
]:
    name = ui + rel
    source = s = read(name)
    for func in funcs:
        def clean(t):
            t = neutral_surfaces(t)
            t = exact(t, ".then(if (LocalVpnFlowDashboard.current) Modifier else Modifier.border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(16.dp)))", "", 1) if ".then(if (LocalVpnFlowDashboard.current) Modifier else Modifier.border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(16.dp)))" in t else t
            for color, radius in [("MaterialTheme.colorScheme.outlineVariant", "16"), ("MaterialTheme.colorScheme.outlineVariant", "18"), ("palette.hairline", "16"), ("borderColor", "16")]:
                # Status strip may use a semantic error/connected border.
                if color == "borderColor":
                    continue
                t = neutral_modifier(t, color, radius)
            return t
        s = change_fn(s, func, clean)
    if s != source:
        set_(name, s)
# 20dp outer inset from 312 remains; server avatar and 32dp settings
# badges retain common centre x28, text x56 and row height >= 64.
assert 8 + 40/2 == 12 + 32/2 == 16 + 24/2 == 28
assert 8 + 40 + 8 == 12 + 32 + 12 == 16 + 24 + 16 == 56
for name, s in pending.items():
    orig = (root/name).read_text()
    assert s != orig, name
    # Do not accidentally remove clickable/selection semantics.
    for token in ("onClick = ", "onCheckedChange = ", ".clickable(", ".selectable(", "RadioButton(", "Checkbox(", "OutlinedTextField(", "OutlinedButton(", "BorderStroke(2.dp"):
        assert s.count(token) == orig.count(token), (name, token)
    imports = re.findall(r"(?m)^import (.*)$", s)
    assert len(imports) == len(set(imports)), name
for name,s in pending.items():
    (root/name).write_text(s)
    print("OBHODUS_313_BORDERLESS_SCOPE", name)
print("OBHODUS_313_BORDERLESS PASS")
