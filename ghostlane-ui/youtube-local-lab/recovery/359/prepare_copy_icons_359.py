#!/usr/bin/env python3
"""Presentation only: concise Russian labels and consistent settings badges."""
from pathlib import Path
import sys
import re
import xml.etree.ElementTree as ET

root=Path(sys.argv[1])/'sharedUI/src'
res=root/'commonMain/composeResources'
ru=res/'values-ru/strings.xml'
def once(s,a,b):
    if s.count(a)!=1: raise RuntimeError(f'expected one anchor: {a[:90]!r} got {s.count(a)}')
    return s.replace(a,b,1)
s=ru.read_text()
before=ET.fromstring(s)
# The owner specifically approved this setting row label; no change to function.
s=once(s,'Уведомления о состоянии подключения.','Статус подключения')
s=once(s,'<string name="obhodus_error_journal">Журнал ошибок</string>',
       '<string name="obhodus_error_journal">Диагностика</string>')
s=once(s,'<string name="obhodus_error_journal_summary">События подключения и отчёт</string>',
       '<string name="obhodus_error_journal_summary">Журнал и отчёт</string>')
# Compact labels only, not sentence-level permission, privacy or error text.
for name in ('obhodus_routes_summary','obhodus_apps_summary','routing_global_summary','routing_russia_summary','obhodus_pdf_failure_caption'):
    match=re.search(r'<string name="'+name+r'">([^<]+)</string>',s)
    if match and match.group(1).endswith('.') and not match.group(1).endswith('...'):
        s=once(s,match.group(0),match.group(0).replace(match.group(1),match.group(1)[:-1]))
after=ET.fromstring(s)
assert [n.attrib for n in before]==[n.attrib for n in after]
ru.write_text(s)

drawable=res/'drawable'
ns='{http://schemas.android.com/apk/res/android}'
for name in ('obhodus_menu_updates.xml','obhodus_menu_updates_dark.xml'):
    p=drawable/name
    s=p.read_text()
    old=ET.fromstring(s)
    assert old.attrib[ns+'viewportWidth']=='32' and old.attrib[ns+'viewportHeight']=='32'
    paths=old.findall('path')
    assert paths[1].attrib[ns+'pathData']=='M8 9H24 M8 16H24 M8 23H24'
    s=once(s,'android:strokeWidth="1.85"','android:strokeWidth="1.65"')
    # Preserve the three equal lines and the exact existing blue rounded tile.
    ET.fromstring(s)
    p.write_text(s)
# Same vector geometry as Routes/Apps/Notifications: 32-unit viewport, 8-unit
# corner radius, rounded 1.85-unit stroke. Calm red instead of a bare glyph.
for name,bg,ink in [('obhodus_menu_youtube.xml','#F7CAC8','#A33D39'),('obhodus_menu_youtube_dark.xml','#5A3433','#F7CDCA')]:
    p=drawable/name
    assert not p.exists()
    s=f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="32dp" android:height="32dp"
    android:viewportWidth="32" android:viewportHeight="32">
    <path android:fillColor="{bg}" android:pathData="M8 0H24Q32 0 32 8V24Q32 32 24 32H8Q0 32 0 24V8Q0 0 8 0Z"/>
    <path android:fillColor="#00000000" android:strokeColor="{ink}" android:strokeWidth="1.85"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M10 8.5H22Q25.5 8.5 25.5 12V20Q25.5 23.5 22 23.5H10Q6.5 23.5 6.5 20V12Q6.5 8.5 10 8.5Z"/>
    <path android:fillColor="{ink}" android:pathData="M13 11.8L20 16L13 20.2Z"/>
</vector>
'''
    ET.fromstring(s)
    p.write_text(s)
p=root/'androidMain/kotlin/org/olcbox/app/ui/activities/YoutubeExperimentSettingsCard353.kt'
s=p.read_text()
for i in ('androidx.compose.foundation.Canvas','androidx.compose.ui.geometry.CornerRadius','androidx.compose.ui.geometry.Offset','androidx.compose.ui.geometry.Size','androidx.compose.ui.graphics.Path','androidx.compose.ui.graphics.StrokeJoin','androidx.compose.ui.graphics.drawscope.Stroke'):
    s=once(s,f'import {i}\n','')
s=once(s,'import org.olcbox.app.ui.theme.obhodusSettingsIconColor\n','''import org.olcbox.app.ui.theme.obhodusSettingsIconColor
import androidx.compose.ui.graphics.luminance
import org.jetbrains.compose.resources.painterResource
import multiplatform_app.sharedui.generated.resources.Res
import multiplatform_app.sharedui.generated.resources.obhodus_menu_youtube
import multiplatform_app.sharedui.generated.resources.obhodus_menu_youtube_dark
''')
a=s.index('/** Same 40dp leading footprint as the existing Smart connection row.')
s=s[:a]+'''/** Identical footprint and rounded badge family as the root settings rows. */
@Composable
private fun YoutubeSettingsBadge353() {
    val dark = MaterialTheme.colorScheme.background.luminance() <= .5f
    val badge = if (dark) Res.drawable.obhodus_menu_youtube_dark else Res.drawable.obhodus_menu_youtube
    androidx.compose.foundation.Image(painter = painterResource(badge),
        contentDescription = null, modifier = Modifier.size(40.dp))
}
'''
p.write_text(s)
print('OBHODUS_359_COPY_AND_ICON_SOURCE_PASS')
