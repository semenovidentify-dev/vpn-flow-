#!/usr/bin/env python3
"""316 source overlay, after verified 315 app preflight; never triggers a build."""
from pathlib import Path
import re
import sys
if sys.flags.optimize:
    raise SystemExit("316 requires assertions")
root = Path(sys.argv[1])
ui = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
pending = {}
def one(s, old, new, n=1):
    assert s.count(old) == n, (old[:120], s.count(old), n)
    return s.replace(old, new)
def edit(s, name, change):
    start = s.index("private fun " + name + "(")
    end = s.index("\n}", start) + 2
    return s[:start] + change(s[start:end]) + s[end:]
def store(name, old, new):
    assert old != new
    for token in ("onClick = ", ".clickable(", ".selectable(", "onCheckedChange = ", "ObhodusChoiceIndicator(", "BorderStroke(2.dp", "OutlinedTextField(", "ObhodusStamp()"):
        assert old.count(token) == new.count(token), (name, token)
    pending[name] = new
def remove_import(s):
    if "HorizontalDivider(" not in s:
        s = s.replace("import androidx.compose.material3.HorizontalDivider\n", "")
    return s
name = android + "AndroidAppSettingsSheets.kt"
original = s = (root/name).read_text()
s = one(s, "            Spacer(Modifier.height(16.dp))\n            Text(stringResource(Res.string.obhodus_pdf_parameters), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))\n            val shape = RoundedCornerShape(20.dp)", "            Spacer(Modifier.height(24.dp))\n            val shape = RoundedCornerShape(20.dp)")
s = one(s, "import multiplatform_app.sharedui.generated.resources.obhodus_pdf_parameters\n", "")
assert "stringResource(Res.string.obhodus_pdf_parameters)" not in s
# Remove only the 3 passive root lines and the split selection separator.
s, n = re.subn(r"(?m)^[ \t]+HorizontalDivider\(modifier = Modifier\.padding\(start = 56\.dp\), color = scheme\.outlineVariant\)[ \t]*\n", "", s)
assert n == 3, n
s, n = re.subn(r"(?m)^([ \t]*)if \(index != AndroidSplitTunnelMode\.entries\.lastIndex\)\s*\n[ \t]*HorizontalDivider\(modifier = Modifier\.padding\(start = 56\.dp\), color = MaterialTheme\.colorScheme\.outlineVariant\)[ \t]*\n", "", s)
assert n == 1, n
s = one(s, "AndroidSplitTunnelMode.entries.forEachIndexed { index, mode ->", "AndroidSplitTunnelMode.entries.forEach { mode ->")
def root_row(t):
    # Same 40dp badge and leading edge as server avatar. Keep 12dp gap,
    # 12dp vertical insets and 16dp trailing inset; text 56 -> 60dp.
    t = one(t, ".padding(start = 12.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)", ".padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)")
    t = one(t, "Modifier.size(32.dp).alpha(alpha)", "Modifier.size(40.dp).alpha(alpha)")
    t = one(t, "Box(Modifier.size(32.dp)", "Box(Modifier.size(40.dp)")
    t = one(t, "modifier = Modifier.size(24.dp))", "modifier = Modifier.size(30.dp))")
    assert "Spacer(Modifier.width(12.dp))" in t
    return t
s = edit(s, "PdfSettingsRow", root_row)
def choice(t):
    t = one(t, ".padding(horizontal = 16.dp, vertical = 12.dp)", ".padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)")
    # A full 40dp leading slot, 30dp glyph, unchanged trailing radio.
    t = one(t, "Icon(icon, null, tint = obhodusSettingsIconColor().copy(alpha = alpha), modifier = Modifier.size(24.dp))", "Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {\n            Icon(icon, null, tint = obhodusSettingsIconColor().copy(alpha = alpha), modifier = Modifier.size(30.dp))\n        }")
    t = one(t, "Spacer(Modifier.width(16.dp))", "Spacer(Modifier.width(12.dp))")
    return t
s = edit(s, "SplitTunnelRoutingOption", choice)
assert "HorizontalDivider(" not in s
store(name, original, remove_import(s))
name = ui + "components/RoutingSettingsScreen.kt"
original = s = (root/name).read_text()
s, n = re.subn(r"(?m)^([ \t]*)if \(index != availableModes\.lastIndex\)\s*\n[ \t]*HorizontalDivider\(modifier = Modifier\.padding\(start = 56\.dp\), color = MaterialTheme\.colorScheme\.outlineVariant\)[ \t]*\n", "", s)
assert n == 1, n
s = one(s, "availableModes.forEachIndexed { index, mode ->", "availableModes.forEach { mode ->")
s = edit(s, "RoutingChoiceRow", choice)
def value_row(t):
    t = one(t, ".padding(horizontal = 16.dp, vertical = 12.dp).heightIn(min = 40.dp)", ".padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp).heightIn(min = 40.dp)")
    # Match the leading Icon only: keep the trailing chevron's geometry.
    t, n = re.subn(r"(?m)^([ \t]*)Icon\(icon, null, ([^\n]*?)modifier = Modifier\.size\(24\.dp\)\)$", r"\1Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {\n\1    Icon(icon, null, \2modifier = Modifier.size(30.dp))\n\1}", t)
    assert n == 1, n
    t = one(t, "Spacer(Modifier.width(16.dp))", "Spacer(Modifier.width(12.dp))")
    return t
s = edit(s, "RoutingValueRow", value_row)
assert "HorizontalDivider(" not in s
store(name, original, remove_import(s))
# Shared settings toggle/action rows also drew a 1dp hairline. Keep the
# public showDivider argument for all existing callers, remove its rendering.
name = ui + "components/kit/PkSheet.kt"
original = s = (root/name).read_text()
s = one(s, "/** The hairline between two rows of one card. Never above the first. */\n@Composable\nprivate fun PkRowDivider(show: Boolean) {\n    if (!show) return\n    Box(\n        Modifier\n            .fillMaxWidth()\n            .height(1.dp)\n            .background(MaterialTheme.colorScheme.outlineVariant)\n    )\n}\n\n", "")
s = one(s, "        PkRowDivider(showDivider)\n", "")
assert "PkRowDivider(" not in s
store(name, original, s)
# Bring the earlier 220ms colour and 180ms label cadence back without
# reintroducing overlapping labels or a continuously running animation.
name = ui + "features/home/HomeScreenContent.kt"
original = s = (root/name).read_text()
def power(t):
    t = one(t, "animationSpec = tween(260))", "animationSpec = tween(220))", 3)
    t = one(t, "labelAlpha.animateTo(0f, tween(80))", "labelAlpha.animateTo(0f, tween(60))")
    t = one(t, "labelAlpha.animateTo(1f, tween(160))", "labelAlpha.animateTo(1f, tween(120))")
    assert "shownLabel = label" in t and "clearAndSetSemantics { contentDescription = label }" in t
    assert "Modifier.fillMaxWidth().heightIn(min = 56.dp)" in t
    assert "shape = androidx.compose.foundation.shape.CircleShape" in t or "shape = CircleShape" in t
    return t
s = edit(s, "FlowPowerButton", power)
store(name, original, s)
assert 8 + 40 + 12 == 60 and 12 + 32 + 12 == 56
assert len(pending) == 4
for name, s in pending.items():
    (root/name).write_text(s)
    print("OBHODUS_316_SETTINGS_SCOPE", name)
print("OBHODUS_316_SETTINGS_MOTION_SOURCE PASS")
