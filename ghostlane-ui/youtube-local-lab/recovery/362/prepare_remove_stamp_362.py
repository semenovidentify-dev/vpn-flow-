#!/usr/bin/env python3
"""Remove purely decorative settings stamp from verified 361; preserve shape, nav and network."""
from pathlib import Path
import hashlib,sys
p=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='f0a43d94379a56328fe5796fff0f692219909647f3967692c37745bf271a3c98', 'Unexpected 361 settings baseline'
s=p.read_text()
old='''            Column(Modifier.fillMaxWidth().padding(top = 24.dp)) {
            ObhodusStamp()
        }
'''
assert s.count(old)==1
s=s.replace(old,'')
assert s.count('                ObhodusStamp()\n')==2
s=s.replace('                ObhodusStamp()\n','')
start=s.index('@Composable\nprivate fun ObhodusStamp()')
end=s.index('@Composable\nprivate fun PdfSettingsRow',start)
s=s[:start]+s[end:]
assert s.count('import androidx.compose.ui.draw.rotate\n')==1
s=s.replace('import androidx.compose.ui.draw.rotate\n','')
for name in ("ObhodusLime","ObhodusInk"):
    line=f"import org.olcbox.app.ui.theme.{name}\n"
    assert s.count(name)==1 and s.count(line)==1
    s=s.replace(line,'')
assert 'ObhodusStamp' not in s and 'ОДОБРЕНО РОСКОМОБХОДОМ' not in s
assert 'YoutubeExperimentSettingsCard353(youtubeSettings)' in s
assert 'onDiagnosticsClick' in s and 'CurrentAppInfo.value.version' in s
p.write_text(s)
print("OBHODUS_362_SETTINGS_STAMP_REMOVED PASS")
