#!/usr/bin/env python3
"""336: restore bright brand on large surfaces; keep small control contrast."""
from pathlib import Path
import sys
import re
import xml.etree.ElementTree as ET

UI = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
ANDROID = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/"
DRAWABLE = "sharedUI/src/commonMain/composeResources/drawable/"
SCOPE = {
    UI + "theme/ObhodusColors.kt",
    UI + "features/home/ObhodusArtwork.kt",
    ANDROID + "theme/Theme.android.kt",
    ANDROID + "activities/AndroidMainScreen.kt",
    ANDROID + "activities/AndroidAppSettingsSheets.kt",
    DRAWABLE + "obhodus_menu_smart.xml",
    DRAWABLE + "obhodus_menu_smart_dark.xml",
}

def one(s,a,b):
    assert s.count(a) == 1, (a[:140],s.count(a))
    return s.replace(a,b,1)

def span(s,name):
    hits = list(re.finditer(r"(?m)^(?:(?:private|internal|public) )?fun " + re.escape(name) + r"\(",s))
    assert len(hits) == 1, (name,len(hits))
    a = hits[0].start()
    return a,s.index("\n}",a)+2

def edit(s,name,f):
    a,b = span(s,name)
    return s[:a]+f(s[a:b])+s[b:]

def apply(root):
    root = Path(root).resolve()
    pending = {}
    p = UI+"theme/ObhodusColors.kt"
    s = (root/p).read_text()
    s = one(s,"internal val ObhodusLime = Color(0xFFC6E63A)",
        """internal val ObhodusLime = Color(0xFFD7FF3E)
// Smaller filled controls need a slightly calmer lime; large brand elements do not.
internal val ObhodusSmallLime = Color(0xFFC6E63A)""")
    # Keep the 335 radio outline/dot on white, without a filled circle.
    assert "Color(0xFF879B21)" in s and "val accent = obhodusControlAccent()" in s
    assert "drawCircle(color = accent.copy(alpha = alpha), radius = 4.dp.toPx())" in s
    assert "fun obhodusActionGreen(" not in s
    s = s.rstrip()+"""

/** Readable green text on the light card; brand lime on dark surfaces. */
@Composable
internal fun obhodusActionGreen(): Color =
    if (MaterialTheme.colorScheme.surfaceContainerLow.luminance() > .5f) Color(0xFF61770E)
    else ObhodusLime
"""
    pending[p]=s
    p=UI+"features/home/ObhodusArtwork.kt"
    s=(root/p).read_text()
    assert re.search("C6E63A",s,re.IGNORECASE)
    pending[p]=re.sub("C6E63A","D7FF3E",s,flags=re.IGNORECASE)
    p=ANDROID+"theme/Theme.android.kt"
    s=(root/p).read_text()
    s=one(s,"flowSystemPalette(scheme).copy(accent = ObhodusLime, accentSoft = ObhodusLime.copy(alpha = .10f))",
        "flowSystemPalette(scheme).copy(accent = ObhodusSmallLime, accentSoft = ObhodusSmallLime.copy(alpha = .10f))")
    pending[p]=s

    p=ANDROID+"activities/AndroidMainScreen.kt"
    s=(root/p).read_text()
    def server(t):
        t=one(t,"""containerColor = org.olcbox.app.ui.theme.ObhodusLime,
                    contentColor = org.olcbox.app.ui.theme.ObhodusInk,
                    disabledContainerColor = scheme.surfaceContainerHighest,
                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)""",
            """containerColor = androidx.compose.ui.graphics.Color.Transparent,
                    contentColor = org.olcbox.app.ui.theme.obhodusActionGreen(),
                    disabledContainerColor = androidx.compose.ui.graphics.Color.Transparent,
                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)""")
        assert "androidx.compose.material3.TextButton(" in t
        assert "modifier = Modifier.heightIn(min = 48.dp)" in t
        assert "expectedId = selected.storageId" in t and "enabled = enabled && !importing" in t
        return t
    pending[p]=edit(s,"ObhodusSettingsServers",server)

    p=ANDROID+"activities/AndroidAppSettingsSheets.kt"
    s=(root/p).read_text()
    s=one(s,"""Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 8.dp, bottom = 8.dp))""",
        """Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 8.dp))""")
    s=one(s,"import org.olcbox.app.ui.theme.ObhodusLime\n","import org.olcbox.app.ui.theme.ObhodusSmallLime\n") if s.count("ObhodusLime")==2 else s
    if "import org.olcbox.app.ui.theme.ObhodusSmallLime\n" not in s:
        s=one(s,"import org.olcbox.app.ui.theme.ObhodusLime\n",
            "import org.olcbox.app.ui.theme.ObhodusLime\nimport org.olcbox.app.ui.theme.ObhodusSmallLime\n")
    def switch(t):
        t=one(t,"val track = if (checked) ObhodusLime else scheme.surfaceContainerHighest",
            "val track = if (checked) ObhodusSmallLime else scheme.surfaceContainerHighest")
        assert "Color.White" in t and "Modifier.size(width = 44.dp, height = 26.dp)" in t
        return t
    s=edit(s,"SmartConnectionSwitch334",switch)
    assert s.count("SmartConnectionSettingsRow334()")==2
    assert 'Text("VPN автоматически на LTE",' in s
    assert "SmartConnectionControl334.arm(context)" in s and "SmartConnectionControl334.disarm(context)" in s
    pending[p]=s

    # Original abstract cloud / code glyph; same 32dp rounded badge and theme colors.
    ns="{http://schemas.android.com/apk/res/android}"
    for name in ("obhodus_menu_smart.xml","obhodus_menu_smart_dark.xml"):
        p=DRAWABLE+name
        old=(root/p).read_text()
        v=ET.fromstring(old)
        paths=list(v.iter("path"))
        assert len(paths)==3 and v.get(ns+"width")==v.get(ns+"height")=="32dp"
        bg=paths[0].get(ns+"fillColor")
        ink=paths[1].get(ns+"strokeColor")
        assert bg and ink
        data=f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="32dp" android:height="32dp"
    android:viewportWidth="32" android:viewportHeight="32">
    <path android:fillColor="{bg}" android:pathData="M8 0H24Q32 0 32 8V24Q32 32 24 32H8Q0 32 0 24V8Q0 0 8 0Z"/>
    <path android:fillColor="#00000000" android:strokeColor="{ink}" android:strokeWidth="1.85"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M9.3 24H23A4.5 4.5 0 0 0 23.6 15.1A7.6 7.6 0 0 0 9 13.5A5.3 5.3 0 0 0 9.3 24Z M13.5 16L10.5 19L13.5 22 M18.5 16L21.5 19L18.5 22"/>
</vector>
'''
        ET.fromstring(data)
        pending[p]=data
    assert set(pending)==SCOPE
    for p,s in pending.items():
        assert s!=(root/p).read_text(), p
        imports=re.findall(r"(?m)^import (.*)$",s)
        assert len(imports)==len(set(imports)),p
    for p,s in sorted(pending.items()):
        (root/p).write_text(s)
        print("OBHODUS_336_UI_SCOPE",p)
    print("OBHODUS_336_UI_SOURCE PASS")

if __name__=="__main__":
    if sys.flags.optimize or len(sys.argv)!=2:
        raise SystemExit("use <verified 335 effective app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
