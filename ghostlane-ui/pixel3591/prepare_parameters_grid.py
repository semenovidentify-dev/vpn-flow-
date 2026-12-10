#!/usr/bin/env python3
"""315 source-only: align Parameters with Connection on the root settings grid."""
from pathlib import Path
import re
import sys
p = Path(sys.argv[1]) / "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt"
s = p.read_text()
begin = s.index("private fun ConnectionSettingsContent(")
end = s.index("\n}", begin) + 2
part = s[begin:end]
old = "            Spacer(Modifier.height(24.dp))\n            val shape = RoundedCornerShape(20.dp)"
new = "            Spacer(Modifier.height(16.dp))\n            Text(stringResource(Res.string.obhodus_pdf_parameters), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))\n            val shape = RoundedCornerShape(20.dp)"
assert part.count(old) == 1, "315 settings anchor changed"
assert "stringResource(Res.string.obhodus_pdf_parameters)" not in part
assert "Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))" in part
assert ".padding(start = 20.dp, end = 20.dp, bottom = 52.dp)" in part
out = s[:begin] + part.replace(old, new, 1) + s[end:]
imp = "import multiplatform_app.sharedui.generated.resources.obhodus_pdf_parameters\n"
if imp not in out:
    anchor = "import multiplatform_app.sharedui.generated.resources.obhodus_pdf_connection\n"
    assert out.count(anchor) == 1
    out = out.replace(anchor, anchor + imp, 1)
assert out.count(imp) == 1
assert out.count("stringResource(Res.string.obhodus_pdf_parameters)") == 1
for token in ("onClick = ", ".clickable(", "PdfSettingsRow(", "onBack", "onRoutingClick", "onSplitTunnelingClick", "ObhodusStamp()"):
    assert out.count(token) == s.count(token), token
assert not any(line.rstrip() != line for line in new.splitlines())
p.write_text(out)
print("OBHODUS_315_PARAMETERS_GRID PASS", 20+12)
