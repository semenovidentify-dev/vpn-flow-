#!/usr/bin/env python3
"""337: brighter small indicators and text action, symmetric automation spark."""
from pathlib import Path
import sys
import re
import xml.etree.ElementTree as ET

UI = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
DRAWABLE = "sharedUI/src/commonMain/composeResources/drawable/"
SCOPE = {
    UI + "theme/ObhodusColors.kt",
    DRAWABLE + "obhodus_menu_smart.xml",
    DRAWABLE + "obhodus_menu_smart_dark.xml",
}
NS = "{http://schemas.android.com/apk/res/android}"
# Exact 90-degree rotational symmetry around (16,16). No eyes or face.
SPARK = "M16 6.5 C17 12.1 19.9 15 25.5 16 C19.9 17 17 19.9 16 25.5 C15 19.9 12.1 17 6.5 16 C12.1 15 15 12.1 16 6.5 Z"

def one(s,a,b):
    assert s.count(a) == 1, (a[:140],s.count(a))
    return s.replace(a,b,1)

def apply(root):
    root = Path(root).resolve()
    pending = {}
    p = UI+"theme/ObhodusColors.kt"
    s = (root/p).read_text()
    assert "internal val ObhodusLime = Color(0xFFD7FF3E)" in s
    assert "internal val ObhodusSmallLime = Color(0xFFC6E63A)" in s
    s = one(s, "Color(0xFF879B21)", "Color(0xFFB4CF31)")
    s = one(s, """internal fun obhodusActionGreen(): Color =
    if (MaterialTheme.colorScheme.surfaceContainerLow.luminance() > .5f) Color(0xFF61770E)
    else ObhodusLime""",
        """internal fun obhodusActionGreen(): Color = ObhodusLime""")
    s = one(s, "/** Readable green text on the light card; brand lime on dark surfaces. */",
        "/** Owner-approved exact brand lime for the borderless text action. */")
    assert "val accent = obhodusControlAccent()" in s
    assert "drawCircle(color = accent.copy(alpha = alpha), radius = 4.dp.toPx())" in s
    pending[p] = s

    # Verify the actual text-only action stays transparent and the existing
    # switch and smart-connection behavior are not rewritten.
    android = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
    server = (root/(android+"AndroidMainScreen.kt")).read_text()
    assert "contentColor = org.olcbox.app.ui.theme.obhodusActionGreen()" in server
    assert "containerColor = androidx.compose.ui.graphics.Color.Transparent" in server
    sheet = (root/(android+"AndroidAppSettingsSheets.kt")).read_text()
    assert 'Text("VPN автоматически на LTE",' in sheet
    assert "val track = if (checked) ObhodusSmallLime" in sheet
    assert sheet.count("SmartConnectionSettingsRow334()") == 2

    for name in ("obhodus_menu_smart.xml","obhodus_menu_smart_dark.xml"):
        p = DRAWABLE+name
        old = (root/p).read_text()
        v = ET.fromstring(old)
        paths = list(v.iter("path"))
        assert len(paths) == 2 and v.get(NS+"width") == v.get(NS+"height") == "32dp"
        assert v.get(NS+"viewportWidth") == v.get(NS+"viewportHeight") == "32"
        assert "M9.3 24H23" in paths[1].get(NS+"pathData")
        data = one(old, paths[1].get(NS+"pathData"), SPARK)
        after = list(ET.fromstring(data).iter("path"))
        assert after[0].attrib == paths[0].attrib
        assert after[1].get(NS+"strokeWidth") == "1.85"
        assert after[1].get(NS+"strokeLineJoin") == "round"
        assert after[1].get(NS+"strokeLineCap") == "round"
        assert after[1].get(NS+"pathData") == SPARK
        assert {k:v for k,v in after[1].attrib.items() if k != NS+"pathData"} == {k:v for k,v in paths[1].attrib.items() if k != NS+"pathData"}
        pending[p] = data
    assert set(pending) == SCOPE
    for p,s in pending.items():
        assert s != (root/p).read_text(), p
        imports = re.findall(r"(?m)^import (.*)$",s)
        assert len(imports) == len(set(imports)),p
    for p,s in sorted(pending.items()):
        (root/p).write_text(s)
        print("OBHODUS_337_UI_SCOPE",p)
    print("OBHODUS_337_UI_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <verified 336 effective app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
