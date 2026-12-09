#!/usr/bin/env python3
"""311 settings geometry: apply after the approved PDF overlay, no callback edits."""
from pathlib import Path
import re
import sys
root = Path(sys.argv[1])
main_path = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
routing_path = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt"
sheet_path = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt"
pending = {}
def one(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("Unexpected settings geometry anchor: " + old[:100])
    return s.replace(old, new, 1)
for name, old, new in [
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt", "            .padding(horizontal = 16.dp, vertical = 10.dp),\n            verticalAlignment = Alignment.CenterVertically) {\n            androidx.compose.foundation.Image(painterResource(Res.drawable.obhodus_pdf_cat_avatar),\n                contentDescription = null, modifier = Modifier.size(40.dp))\n            Spacer(Modifier.size(12.dp))", "            .padding(start = 8.dp, end = 8.dp, top = 8.dp, bottom = 8.dp),\n            verticalAlignment = Alignment.CenterVertically) {\n            androidx.compose.foundation.Image(painterResource(Res.drawable.obhodus_pdf_cat_avatar),\n                contentDescription = null, modifier = Modifier.size(40.dp))\n            Spacer(Modifier.size(8.dp))"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt", "                shape = RoundedCornerShape(28.dp),\n                border = androidx.compose.foundation.BorderStroke(2.dp, scheme.onSurface.copy(alpha = if (enabled) 1f else .38f)),", "                shape = RoundedCornerShape(12.dp),\n                modifier = Modifier.heightIn(min = 48.dp),\n                border = androidx.compose.foundation.BorderStroke(2.dp, scheme.onSurface.copy(alpha = if (enabled) 1f else .38f)),"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt", "            Surface(modifier = Modifier.fillMaxWidth(.90f), shape = RoundedCornerShape(28.dp),", "            Surface(modifier = Modifier.fillMaxWidth(.90f), shape = RoundedCornerShape(32.dp),"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt", "                    Surface(shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainerLow,", "                    Surface(shape = RoundedCornerShape(16.dp), color = MaterialTheme.colorScheme.surfaceContainerLow,"),
]:
    s = pending.get(name, (root / name).read_text())
    pending[name] = one(s, old, new)
s = pending[main_path]
if "import androidx.compose.foundation.layout.heightIn\n" not in s:
    at = s.index("\n", s.index("package "))
    s = s[:at+1] + "import androidx.compose.foundation.layout.heightIn\n" + s[at+1:]
pending[main_path] = s
# Root card R20; its replace button has an 8dp nominal inset -> R12.
# Rules card R20 with 8dp inset -> R12 for contained controls.
s = pending[routing_path]
start = s.index("private fun CustomRulesCard(")
end = s.index("\n}", start) + 2
part = s[start:end]
part = one(part, "Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp))", "Column(modifier = Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp))")
if part.count("shape = RoundedCornerShape(28.dp),") != 2:
    raise SystemExit("Unexpected routing buttons")
part = part.replace("shape = RoundedCornerShape(28.dp),", "shape = RoundedCornerShape(12.dp),\n                    modifier = Modifier.heightIn(min = 48.dp),")
part = one(part, "                singleLine = true,", "                singleLine = true,\n                shape = RoundedCornerShape(12.dp),")
s = s[:start] + part + s[end:]
pending[routing_path] = s
assert 8 + 40/2 == 16 + 24/2
assert 8 + 40 + 8 == 16 + 24 + 16 == 56
assert 20 - 8 == 12 and 32 - 16 == 16
sheet = (root / sheet_path).read_text()
assert ".padding(horizontal = 16.dp, vertical = 12.dp).heightIn(min = 40.dp)" in sheet
assert "Icon(icon, null, tint = scheme.onSurface.copy(alpha = alpha), modifier = Modifier.size(24.dp))" in sheet
assert "uri.openUri(\"https://google.com\")" in sheet
# Only the four direct root settings rows share this composable.
# No placeholder spacer: weighted text uses the recovered 32dp.
# Keep the entire row clickable, its role, font, divider and leading grid.
start = sheet.index("private fun PdfSettingsRow(")
end = sheet.index("\n}", start) + 2
row = sheet[start:end]
row = one(row, "        Spacer(Modifier.width(8.dp))\n        Icon(ObhodusPdfIcons.Chevron, null, tint = scheme.onSurfaceVariant.copy(alpha = alpha), modifier = Modifier.size(24.dp))\n", "")
assert "ObhodusPdfIcons.Chevron" not in row
assert "clickable(enabled = enabled, role = androidx.compose.ui.semantics.Role.Button, onClick = onClick)" in row
assert ".padding(horizontal = 16.dp, vertical = 12.dp).heightIn(min = 40.dp)" in row
assert "Spacer(Modifier.width(16.dp))" in row
assert "Column(Modifier.weight(1f))" in row
sheet = sheet[:start] + row + sheet[end:]
# Owner wants the stamp only; keep the version in the Updates row.
sheet = one(sheet, "            Text(\"Обходус · v\" + CurrentAppInfo.value.version.removePrefix(\"v\"),\n                modifier = Modifier.fillMaxWidth(), textAlign = androidx.compose.ui.text.style.TextAlign.Center,\n                style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)\n", "")
assert "ObhodusStamp()" in sheet
pending[sheet_path] = sheet
for name, s in pending.items():
    imports = re.findall(r"(?m)^import (.*)$", s)
    assert len(imports) == len(set(imports)), name
    (root / name).write_text(s)
print("OBHODUS_SETTINGS_GEOMETRY PASS: 56dp label grid; nested radii 20/12, 32/16; direct rows without chevrons")
