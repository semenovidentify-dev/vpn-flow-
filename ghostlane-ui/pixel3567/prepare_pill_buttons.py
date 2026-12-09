#!/usr/bin/env python3
"""313 post-312 UI overlay: fully rounded standalone action buttons, not cards or text fields."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
PILL = "androidx.compose.foundation.shape.CircleShape"
def replace(name, old, new, count=1):
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != count:
        raise SystemExit("Unexpected 3567 button anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new)
replace("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt", "shape = RoundedCornerShape(32.dp), border = BorderStroke(2.dp, borderColor)", "shape = " + PILL + ", border = BorderStroke(2.dp, borderColor)")
replace("sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt", "shape = RoundedCornerShape(12.dp),\n                modifier = Modifier.heightIn(min = 48.dp),", "shape = " + PILL + ",\n                modifier = Modifier.heightIn(min = 48.dp),")
replace("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt", "shape = RoundedCornerShape(8.dp),\n                    modifier = Modifier.heightIn(min = 48.dp),", "shape = " + PILL + ",\n                    modifier = Modifier.heightIn(min = 48.dp),", 2)
replace("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/components/AddConfigurationSheet.kt", "val shape = RoundedCornerShape(if (flow) 20.dp else 15.dp)", "val shape = " + PILL)
# The shared sheet helper's Material3 path uses explicit pill shape, rather
# than relying on a version-dependent default. Legacy branch shares PILL.
for button in ("Button", "OutlinedButton"):
    old = "androidx.compose.material3." + button + "(onClick = onClick, modifier = modifier.fillMaxWidth(), enabled = enabled)"
    new = old[:-1] + ", shape = " + PILL + ")"
    replace("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/components/AddConfigurationSheet.kt", old, new)
# Guard the previously approved field and card geometry; only the two
# action buttons inside this card must have changed.
s = pending[root / "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt"]
start = s.index("private fun CustomRulesCard(")
end = s.index("\n}", start) + 2
part = s[start:end]
assert part.count("shape = " + PILL) == 2
assert "singleLine = true,\n                shape = RoundedCornerShape(8.dp)," in part
assert "shape = RoundedCornerShape(20.dp)" in part
assert "settings.withTunnelRule(rule)" in part and "settings.withDirectRule(rule)" in part
assert part.count("modifier = Modifier.heightIn(min = 48.dp)") == 2
for p, s in pending.items():
    p.write_text(s)
print("OBHODUS_313_PILL_BUTTONS PASS: 4 explicit Android actions and shared sheet button")
