#!/usr/bin/env python3
"""346 owner-approved UI-only finish. Preserve all connection behavior."""
from pathlib import Path
import sys
ROOT=Path(sys.argv[1]).resolve()
BASE=ROOT/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
DRAWABLE=ROOT/"sharedUI/src/commonMain/composeResources/drawable"
def one(s,a,b):
    assert s.count(a)==1,(a[:160],s.count(a))
    return s.replace(a,b,1)
p=BASE/"ui/activities/AndroidAppSettingsSheets.kt"
s=p.read_text()
s=one(s,'''                serverContent()
                Spacer(Modifier.height(8.dp))
                SmartConnectionSettingsRow334()''','''                serverContent()
                SmartConnectionSettingsRow334()''')
s=one(s,'''PdfSettingsRow("Панель управления",
                    CurrentAppInfo.value.version.removePrefix("v"),
                    ObhodusPdfIcons.Download, true, valueOnRight = true)''','''PdfSettingsRow("Панель управления",
                    stringResource(Res.string.obhodus_pdf_version) + " " + CurrentAppInfo.value.version.removePrefix("v"),
                    ObhodusPdfIcons.Download, true)''')
assert 'android.net.Uri.parse("https://31.77.12.17/")' in s
assert 'android.content.Intent.CATEGORY_BROWSABLE' in s
p.write_text(s)

p=BASE/"ui/activities/AndroidMainScreen.kt"
s=p.read_text()
a=s.index("    if (selected != null && accountOpen342)")
b=s.index("    if (locations.isEmpty()) Column(",a)
part=s[a:b]
# A close X, same 56dp hit target and same callback/position as the root.
part=one(part,'Icon(org.olcbox.app.ui.icons.ObhodusPdfIcons.Back, "Назад",',
    'Icon(org.olcbox.app.ui.icons.ObhodusPdfIcons.Close, "Закрыть подключение",')
assert 'IconButton(onClick = { accountOpen342 = false }, enabled = !importing, modifier = Modifier.offset(x = 4.dp).size(56.dp))' in part
assert part.index("BundleChoices343") < part.index('Text("Заменить"')
s=s[:a]+part+s[b:]
p.write_text(s)

p=BASE/"vpn/ReserveSettings338.kt"
s=p.read_text()
s=one(s,"import org.olcbox.app.ui.icons.ObhodusPdfIcons\n","import org.olcbox.app.ui.icons.ObhodusPdfIcons\nimport org.olcbox.app.ui.activities.obhodusSettingsRowPadding345\n")
a=s.index("internal fun BundleChoices343(")
b=s.index("\n}",a)+2
part=s[a:b]
part=one(part,"Column(Modifier.fillMaxWidth().padding(16.dp).selectableGroup())",
    "Column(Modifier.fillMaxWidth().selectableGroup())")
part=one(part,'''Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(
                    selected = selected, enabled = enabled, role = Role.RadioButton,
                    onClick = { store.choose(key); mode = store.mode }),''',
    '''Row(Modifier.fillMaxWidth().selectable(
                    selected = selected, enabled = enabled, role = Role.RadioButton,
                    onClick = { store.choose(key); mode = store.mode })
                    .obhodusSettingsRowPadding345().heightIn(min = 40.dp),''')
part=one(part,'''                    ObhodusChoiceIndicator(selected = selected, enabled = enabled)
                    Text(title,''','''                    Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {
                        ObhodusChoiceIndicator(selected = selected, enabled = enabled)
                    }
                    Text(title,''')
assert "store.choose(key); mode = store.mode" in part
s=s[:a]+part+s[b:]
p.write_text(s)

# Exact existing blue badge and round-capped line thickness; only 3 horizontal
# strokes, no dots, vertical sliders, new color or new image asset.
for name in ("obhodus_menu_updates.xml","obhodus_menu_updates_dark.xml"):
    p=DRAWABLE/name
    s=p.read_text()
    s=one(s,"M8 9h6m4 0h6M14 6.5v5M8 16h11m4 0h1M19 13.5v5M8 23h3m4 0h9M11 20.5v5",
        "M8 9H24 M8 16H24 M8 23H24")
    p.write_text(s)
print("OBHODUS_346_PRESENTATION_SOURCE PASS")
