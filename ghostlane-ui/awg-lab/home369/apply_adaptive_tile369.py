#!/usr/bin/env python3
"""Independent tile stage; preserve LTE identity and Wi-Fi legacy by default.
Optional explicit retirement removes old Wi-Fi component (Android may require manual removal)."""
from pathlib import Path
import sys,re
root=Path(sys.argv[1]);here=Path(__file__).parent
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/ObhodusRouteTileLab.kt';s=p.read_text()
a='class ObhodusLteTileLab:ObhodusRouteTileLab(){override val wifi=false}'
assert s.count(a)==1
s=s.replace(a,'class ObhodusLteTileLab:AdaptiveTile369()',1)
p.write_text(s);p.with_name('AdaptiveTile369.kt').write_bytes((here/'AdaptiveTile369.kt').read_bytes())
p=root/'androidApp/src/main/AndroidManifest.xml';s=p.read_text();assert s.count('android:label="Обходус LTE"')==1
s=s.replace('android:label="Обходус LTE"','android:label="Обходус"',1)
if '--retire-wifi' in sys.argv[2:]:
 s,n=re.subn(r'        <service\s+android:name="org\.olcbox\.app\.vpn\.service\.engine\.ObhodusWifiTileLab".*?</service>\n', '',s,flags=re.S);assert n==1
 t=root/'sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/AutomationReceiverSourceTest.kt';v=t.read_text()
 a='                "org.olcbox.app.vpn.service.engine.ObhodusWifiTileLab",\n';assert v.count(a)==1;v=v.replace(a,'',1)
 a='for(mode in listOf("Wifi","Lte"))';assert v.count(a)==1;v=v.replace(a,'for(mode in listOf("Lte"))',1);t.write_text(v)
p.write_text(s)
print('ADAPTIVE_TILE_369_APPLIED')
