#!/usr/bin/env python3
"""Independent tile stage; preserve LTE identity and Wi-Fi legacy by default.
Optional explicit retirement removes old Wi-Fi component (Android may require manual removal)."""
from pathlib import Path
import sys,re,xml.etree.ElementTree as ET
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
 # Owner-approved: remove the redundant original generic tile as well.
 s,n=re.subn(r'        <service\s+android:name="\.QuickSettingsTileService".*?</service>\n', '',s,flags=re.S);assert n==1
 # Retain exact existing LTE component identity, replace LTE-only icon artwork
 # with the existing cat silhouette (no LTE or Wi-Fi glyph).
 icon=root/'androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'
 if not icon.exists():raise ValueError('Missing installed LTE tile resource')
 icon.write_bytes((here/'ic_tile_obhodus_adaptive_369.xml').read_bytes())
 t=root/'sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/AutomationReceiverSourceTest.kt';v=t.read_text()
 a='setOf(".AppActivity", ".QuickSettingsTileService",';assert v.count(a)==1;v=v.replace(a,'setOf(".AppActivity",',1)
 a='                "org.olcbox.app.vpn.service.engine.ObhodusWifiTileLab",\n';assert v.count(a)==1;v=v.replace(a,'',1)
 a='for(mode in listOf("Wifi","Lte"))';assert v.count(a)==1;v=v.replace(a,'for(mode in listOf("Lte"))',1)
 a='        val tags=startTags(manifest())\n        for(mode in listOf("Lte"))';assert v.count(a)==1
 v=v.replace(a,'        val tags=startTags(manifest())\n        assertEquals(1,tags.count { "android.permission.BIND_QUICK_SETTINGS_TILE" in it })\n        for(mode in listOf("Lte"))',1);t.write_text(v)
 ns='{http://schemas.android.com/apk/res/android}'
 services=[x for x in ET.fromstring(s).iter('service') if x.get(ns+'permission')=='android.permission.BIND_QUICK_SETTINGS_TILE']
 assert len(services)==1 and services[0].get(ns+'name')=='org.olcbox.app.vpn.service.engine.ObhodusLteTileLab'
p.write_text(s)
print('ADAPTIVE_TILE_369_APPLIED')
