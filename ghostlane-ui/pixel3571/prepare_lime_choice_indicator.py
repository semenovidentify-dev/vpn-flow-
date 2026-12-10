#!/usr/bin/env python3
"""313 post-3570: neutral selection rows and brand-lime radio indicator."""
from pathlib import Path
import re
import sys
root = Path(sys.argv[1])
pending = {}
def one(s, old, new):
    assert s.count(old) == 1, (old[:120], s.count(old))
    return s.replace(old, new, 1)
for name, fn, radio in [
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt", "RoutingChoiceRow", "androidx.compose.material3.RadioButton(selected = selected, onClick = null, enabled = enabled,\n            colors = androidx.compose.material3.RadioButtonDefaults.colors(selectedColor = scheme.onSurface))"),
    ("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt", "SplitTunnelRoutingOption", "RadioButton(selected = selected, onClick = null, enabled = enabled,\n            colors = androidx.compose.material3.RadioButtonDefaults.colors(selectedColor = scheme.onSurface))"),
]:
    p = root/name
    s = p.read_text()
    start = s.index("private fun "+fn+"(")
    end = s.index("\n}", start)+2
    old = s[start:end]
    part = one(old, ".background(if (selected) scheme.secondaryContainer else scheme.surfaceContainerLow)", ".background(scheme.surfaceContainerLow)")
    part = one(part, "color = scheme.onSurface.copy(alpha = alpha)", "color = (if (selected) scheme.onSurface else scheme.onSurfaceVariant).copy(alpha = alpha)")
    part = one(part, radio, "org.olcbox.app.ui.theme.ObhodusChoiceIndicator(selected = selected, enabled = enabled)")
    assert "tint = obhodusSettingsIconColor().copy(alpha = alpha)" in part
    assert part.count(".selectable(selected = selected, enabled = enabled") == 1
    assert part.count("onClick = onClick") == old.count("onClick = onClick") == 1
    assert "Role.RadioButton" in part
    assert "Modifier.size(24.dp)" in part and "Spacer(Modifier.width(16.dp))" in part
    assert "padding(horizontal = 16.dp, vertical = 12.dp)" in part
    assert "scheme.secondaryContainer" not in part
    pending[p] = s[:start]+part+s[end:]
p = root/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/theme/ObhodusColors.kt"
s = p.read_text()
# The PDF overlay has already replaced the original rebrand palette.
assert "internal val ObhodusLime = Color(0xFFD7FF3E)" in s
assert "internal val ObhodusInk = Color(0xFF17181C)" in s
assert "fun obhodusSettingsIconColor()" in s
assert "fun ObhodusChoiceIndicator(" not in s
at = s.index("\n", s.index("package "))
s = s[:at+1]+"".join("import "+i+"\n" for i in ["androidx.compose.foundation.Canvas","androidx.compose.foundation.layout.size","androidx.compose.ui.Modifier","androidx.compose.ui.graphics.drawscope.Stroke","androidx.compose.ui.unit.dp"] if "import "+i+"\n" not in s)+s[at+1:]
s = s.rstrip()+"\n"+"\n/** Visual-only indicator. The enclosing selectable row owns the radio semantics\n * and the full touch target; no second click or accessibility node. */\n@Composable\ninternal fun ObhodusChoiceIndicator(selected: Boolean, enabled: Boolean) {\n    val gray = obhodusSettingsIconColor()\n    val outline = if (selected) MaterialTheme.colorScheme.onSurface else gray\n    val alpha = if (enabled) 1f else .38f\n    Canvas(Modifier.size(24.dp)) {\n        val radius = 9.5.dp.toPx()\n        if (selected) {\n            drawCircle(color = ObhodusLime.copy(alpha = alpha), radius = radius)\n            drawCircle(color = ObhodusInk.copy(alpha = alpha), radius = 4.dp.toPx())\n        }\n        drawCircle(color = outline.copy(alpha = alpha), radius = radius,\n            style = Stroke(width = 1.8.dp.toPx()))\n    }\n}\n"
pending[p] = s
for p, s in pending.items():
    imports = re.findall(r"(?m)^import (.*)$", s)
    assert len(imports) == len(set(imports)), p
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_313_CHOICE_SCOPE", p.relative_to(root))
print("OBHODUS_313_LIME_CHOICE PASS")
