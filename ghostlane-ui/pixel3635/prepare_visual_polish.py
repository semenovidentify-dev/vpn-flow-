#!/usr/bin/env python3
"""335: presentation-only polish on the fully prepared, verified 334 app."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

UI = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
ANDROID = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/"
DRAWABLE = "sharedUI/src/commonMain/composeResources/drawable/"
OLD = "D7FF3E"
NEW = "C6E63A"

def one(s, a, b):
    assert s.count(a) == 1, (a[:140], s.count(a))
    return s.replace(a, b, 1)

def imp(s, name):
    line = "import " + name + "\n"
    if line in s: return s
    at = s.index("\n", s.index("package ")) + 1
    return s[:at] + line + s[at:]

def span(s, name):
    hits = list(re.finditer(r"(?m)^(?:(?:private|internal|public) )?fun " + re.escape(name) + r"\(", s))
    assert len(hits) == 1, (name, len(hits))
    a = hits[0].start()
    return a, s.index("\n}", a) + 2

def edit(s, name, f):
    a,b = span(s,name)
    return s[:a] + f(s[a:b]) + s[b:]

def color_paths(root):
    # Only existing branded presentation resources, not code outside UI.
    paths = list((root / UI).rglob("*.kt")) + list((root / ANDROID).rglob("*.kt"))
    paths += list((root / DRAWABLE).glob("obhodus_*.xml"))
    return {p.relative_to(root).as_posix() for p in paths
            if re.search(OLD, p.read_text(), re.IGNORECASE)}

def expected_paths(root):
    return color_paths(root) | {
        UI + "theme/ObhodusColors.kt",
        ANDROID + "theme/Theme.android.kt",
        ANDROID + "activities/AndroidMainScreen.kt",
        ANDROID + "activities/AndroidAppSettingsSheets.kt",
        DRAWABLE + "obhodus_menu_smart.xml",
        DRAWABLE + "obhodus_menu_smart_dark.xml",
    }

def robot(bg, ink):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="32dp" android:height="32dp"
    android:viewportWidth="32" android:viewportHeight="32">
    <path android:fillColor="{bg}" android:pathData="M8 0H24Q32 0 32 8V24Q32 32 24 32H8Q0 32 0 24V8Q0 0 8 0Z"/>
    <path android:fillColor="#00000000" android:strokeColor="{ink}" android:strokeWidth="1.85"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M11 10H21Q24.5 10 24.5 13.5V20.5Q24.5 24 21 24H11Q7.5 24 7.5 20.5V13.5Q7.5 10 11 10Z M16 10V6.5 M13.5 6.5H18.5 M5 15V19 M27 15V19 M13 20H19"/>
    <path android:fillColor="{ink}" android:pathData="M13.2 15.7a1.45 1.45 0 1 0 -2.9 0a1.45 1.45 0 1 0 2.9 0Z M21.7 15.7a1.45 1.45 0 1 0 -2.9 0a1.45 1.45 0 1 0 2.9 0Z"/>
</vector>
'''

def apply(root):
    root = Path(root).resolve()
    expected = expected_paths(root)
    pending = {}
    def read(rel): return pending.get(rel, (root / rel).read_text())
    for rel in color_paths(root):
        s = (root/rel).read_text()
        pending[rel] = re.sub(OLD, NEW, s, flags=re.IGNORECASE)
    p = UI + "theme/ObhodusColors.kt"
    s = read(p)
    assert "internal val ObhodusLime = Color(0xFFC6E63A)" in s
    s = one(s, """internal fun obhodusActionGreen(): Color =
    if (MaterialTheme.colorScheme.surfaceContainerLow.luminance() > .5f) Color(0xFF536900)
    else ObhodusLime""", """internal fun obhodusControlAccent(): Color =
    if (MaterialTheme.colorScheme.surfaceContainerLow.luminance() > .5f) Color(0xFF879B21)
    else ObhodusLime""")
    def radio(t):
        t = one(t, "val outline = if (selected) ObhodusLime else gray",
                "val accent = obhodusControlAccent()\n    val outline = if (selected) accent else gray")
        t = one(t, "drawCircle(color = ObhodusLime.copy(alpha = alpha), radius = 4.dp.toPx())",
                "drawCircle(color = accent.copy(alpha = alpha), radius = 4.dp.toPx())")
        return t
    s = edit(s, "ObhodusChoiceIndicator", radio)
    pending[p] = s

    p = ANDROID + "theme/Theme.android.kt"
    s = read(p)
    # The effective theme is produced by apply_polish + apply_rebrand:
    # preserve the actual scheme-derived palette, overriding brand accents only.
    assert "LocalPkPalette provides palette" in s
    s = one(s, "val palette = remember(scheme) { flowSystemPalette(scheme) }",
            "val palette = remember(scheme) { flowSystemPalette(scheme).copy(accent = ObhodusLime, accentSoft = ObhodusLime.copy(alpha = .10f)) }")
    pending[p] = s

    p = ANDROID + "activities/AndroidMainScreen.kt"
    s = read(p)
    def replace_button(t):
        t = one(t, """contentColor = org.olcbox.app.ui.theme.obhodusActionGreen(),
                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)""",
                """containerColor = org.olcbox.app.ui.theme.ObhodusLime,
                    contentColor = org.olcbox.app.ui.theme.ObhodusInk,
                    disabledContainerColor = scheme.surfaceContainerHighest,
                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)""")
        assert "shape = androidx.compose.foundation.shape.CircleShape" in t
        assert "modifier = Modifier.heightIn(min = 48.dp)" in t
        assert "expectedId = selected.storageId" in t and "enabled = enabled && !importing" in t
        return t
    pending[p] = edit(s, "ObhodusSettingsServers", replace_button)

    p = ANDROID + "activities/AndroidAppSettingsSheets.kt"
    s = read(p)
    s = one(s, "                SmartConnectionSettingsRow334()\n", "")
    s = one(s, "            serverContent()\n            Spacer(Modifier.height(24.dp))",
        """            serverContent()
            Spacer(Modifier.height(12.dp))
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                .background(scheme.surfaceContainerLow)) {
                SmartConnectionSettingsRow334()
            }
            Spacer(Modifier.height(24.dp))""")
    for name in ("multiplatform_app.sharedui.generated.resources.obhodus_menu_smart",
                 "multiplatform_app.sharedui.generated.resources.obhodus_menu_smart_dark",
                 "org.jetbrains.compose.resources.painterResource",
                 "androidx.compose.ui.graphics.luminance",
                 "org.olcbox.app.ui.theme.obhodusControlAccent"):
        s = imp(s,name)
    def smart(t):
        t = one(t, '''        Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {
            Icon(ObhodusPdfIcons.Globe, null, tint = obhodusSettingsIconColor(),
                modifier = Modifier.size(30.dp))
        }''', '''        val dark = scheme.background.luminance() <= .5f
        val badge = if (dark) Res.drawable.obhodus_menu_smart_dark else Res.drawable.obhodus_menu_smart
        androidx.compose.foundation.Image(painter = painterResource(badge), contentDescription = null,
            modifier = Modifier.size(40.dp))''')
        t = one(t, 'Text("VPN автоматически на LTE / 5G",', 'Text("VPN автоматически на LTE",')
        assert "padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)" in t
        assert "Spacer(Modifier.width(12.dp))" in t
        assert "SmartConnectionControl334.arm(context)" in t and "SmartConnectionControl334.disarm(context)" in t
        return t
    s = edit(s, "SmartConnectionSettingsRow334", smart)
    def switch(t):
        t = one(t, ".background(track)\n            .padding(3.dp)", """.background(track)
            .border(1.dp, if (checked) obhodusControlAccent() else scheme.outlineVariant, CircleShape)
            .padding(3.dp)""")
        assert "Color.White" in t and "Modifier.size(width = 44.dp, height = 26.dp)" in t
        return t
    s = edit(s, "SmartConnectionSwitch334", switch)
    assert s.count("SmartConnectionSettingsRow334()") == 2  # call plus declaration
    pending[p] = s
    for name,bg,ink in (("obhodus_menu_smart.xml","#CBE9E2","#256858"),
                        ("obhodus_menu_smart_dark.xml","#284A42","#BCEBDD")):
        p = DRAWABLE + name
        assert not (root/p).exists()
        data = robot(bg,ink)
        ET.fromstring(data)
        pending[p] = data
    assert set(pending) == expected, (set(pending)-expected, expected-set(pending))
    for p,s in pending.items():
        assert not re.search(OLD, s, re.IGNORECASE), p
        imports = re.findall(r"(?m)^import (.*)$", s)
        assert len(imports) == len(set(imports)), p
        assert not (root/p).exists() or (root/p).read_text() != s, p
    for p,s in sorted(pending.items()):
        (root/p).write_text(s)
        print("OBHODUS_335_UI_SCOPE",p)
    print("OBHODUS_335_UI_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <verified 334 effective app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
