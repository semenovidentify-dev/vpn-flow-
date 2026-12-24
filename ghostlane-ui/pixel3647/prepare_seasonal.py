#!/usr/bin/env python3
"""347 draft: approved seasonal launcher asset, one-shot safe aliases, exact gear.
No VPN core, transport, room, key, routing or 346 settings changes."""
from pathlib import Path
import base64,hashlib,re,sys,xml.etree.ElementTree as ET
ROOT=Path(sys.argv[1]).resolve(); HERE=Path(__file__).parent
APP=ROOT/"androidApp/src/main"
RES=APP/"res"
def one(s,a,b):
    assert s.count(a)==1,(a[:160],s.count(a))
    return s.replace(a,b,1)
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    assert not p.exists(),str(p)
    p.write_bytes(b if isinstance(b,bytes) else b.encode())
# Exact owner-approved JPEG, no raster edits. Bitmap is an adaptive background
# with the natural central Pixel mask; legacy resource remains opaque square.
jpg=base64.b64decode((HERE/"holiday-launcher.jpg.b64").read_text().strip(),validate=True)
assert len(jpg)==123108 and hashlib.sha256(jpg).hexdigest()=="e4982ebaab3b16700d61d47d21ebbf91985d2ae366bfe9970ef566d271c6f752"
put(RES/"drawable-nodpi/seasonal_launcher_raster_347.jpg",jpg)
put(RES/"drawable/seasonal_launcher_347.xml",'''<?xml version="1.0" encoding="utf-8"?>
<bitmap xmlns:android="http://schemas.android.com/apk/res/android"
    android:src="@drawable/seasonal_launcher_raster_347"
    android:gravity="fill" />
''')
put(RES/"drawable-v26/seasonal_launcher_347.xml",'''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/seasonal_launcher_raster_347" />
    <foreground android:drawable="@android:color/transparent" />
</adaptive-icon>
''')
# API<33 remains on the original normal launcher with receiver disabled:
# no unsafe non-atomic compatibility fallback.
for rel,holiday,normal,supported in (("values",False,True,False),("values-v33",True,False,True)):
    put(RES/rel/"seasonal_launcher_347.xml",f'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="seasonal_holiday_enabled_347">{str(holiday).lower()}</bool>
    <bool name="seasonal_normal_enabled_347">{str(normal).lower()}</bool>
    <bool name="seasonal_supported_347">{str(supported).lower()}</bool>
</resources>
''')
p=APP/"AndroidManifest.xml"
s=p.read_text()
a=s.index('android:name=".AppActivity"')
b=s.index("</activity>",a)+len("</activity>")
part=s[a:b]
pattern=r'\s*<intent-filter>\s*<action android:name="android.intent.action.MAIN"\s*/>\s*<category android:name="android.intent.category.LAUNCHER"\s*/>\s*</intent-filter>'
part,n=re.subn(pattern,"",part,count=1)
assert n==1 and "android.intent.category.LEANBACK_LAUNCHER" in part
assert "android.intent.action.VIEW" in part
aliases='''
        <!-- Both launcher components lead to a disposable bridge task, never
             disable the always-enabled AppActivity which owns the UI. -->
        <activity
            android:name="org.olcbox.app.SeasonalLauncherEntry347"
            android:theme="@android:style/Theme.NoDisplay"
            android:taskAffinity="'''+ "$"+'''{applicationId}.seasonal_entry"
            android:noHistory="true"
            android:excludeFromRecents="true"
            android:exported="false" />
        <activity-alias
            android:name="org.olcbox.app.SeasonalLauncherNormal347"
            android:targetActivity="org.olcbox.app.SeasonalLauncherEntry347"
            android:icon="@drawable/vpnflow_launcher"
            android:enabled="@bool/seasonal_normal_enabled_347"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity-alias>
        <activity-alias
            android:name="org.olcbox.app.SeasonalLauncherHoliday347"
            android:targetActivity="org.olcbox.app.SeasonalLauncherEntry347"
            android:icon="@drawable/seasonal_launcher_347"
            android:enabled="@bool/seasonal_holiday_enabled_347"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity-alias>
        <service
            android:name="org.olcbox.app.SeasonalLauncherCutoffJob347"
            android:enabled="@bool/seasonal_supported_347"
            android:permission="android.permission.BIND_JOB_SERVICE"
            android:exported="true" />
'''
s=s[:a]+part+aliases+s[b:]
if 'android:name="android.permission.RECEIVE_BOOT_COMPLETED"' not in s:
    at=s.index("<uses-permission")
    s=s[:at]+'<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />\n    '+s[at:]
assert "SCHEDULE_EXACT_ALARM" not in s and "USE_EXACT_ALARM" not in s
ET.fromstring(s)
p.write_text(s)
# Entry/date hook lives in the stable Activity, preserving all deep-link/import
# handling and existing app/service lifecycle.
ACT=APP/"kotlin/org/olcbox/app"
p=ACT/"AppActivity.kt";s=p.read_text()
s=one(s,"        super.onCreate(savedInstanceState)\n",
    "        super.onCreate(savedInstanceState)\n        SeasonalLauncherController347.onEntry(applicationContext)\n")
s=one(s,"        super.onNewIntent(intent)\n",
    "        super.onNewIntent(intent)\n        SeasonalLauncherController347.onEntry(applicationContext)\n")
p.write_text(s)
for file in ("SeasonalLauncher347.kt","SeasonalLauncherPolicy347.kt"):
    put(ACT/file,(HERE/file).read_bytes())
put(ROOT/"androidApp/src/test/kotlin/org/olcbox/app/SeasonalLauncherPolicy347Test.kt",
    (HERE/"SeasonalLauncherPolicy347Test.kt").read_bytes())
# Exact Keys/Manager 1.3.10 Settings gear only. Do not change menu panel icon.
p=ROOT/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons/ObhodusPdfIcons.kt"
s=p.read_text()
a=s.index("    val Settings by lazy {")
b=s.index("\n",a)
assert "PDFSettings" in s[a:b]
gear='''    val Settings by lazy {
        ImageVector.Builder("PDFSettingsGear347", 24.dp, 24.dp, 24f, 24f).apply {
            listOf(
                "M10 3H14L14.7 5.6 17 6.9 19.6 6.2 21.6 9.7 19.7 11.6 19.7 12.4 21.6 14.3 19.6 17.8 17 17.1 14.7 18.4 14 21H10L9.3 18.4 7 17.1 4.4 17.8 2.4 14.3 4.3 12.4 4.3 11.6 2.4 9.7 4.4 6.2 7 6.9 9.3 5.6Z",
                "M8.6 12 A3.4 3.4 0 1 1 15.4 12 A3.4 3.4 0 1 1 8.6 12 Z"
            ).forEach { data ->
                addPath(pathData = addPathNodes(data), fill = null, stroke = SolidColor(Color.Black),
                    strokeLineWidth = 1.9f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round)
            }
        }.build()
    }'''
s=s[:a]+gear+s[b:]
p.write_text(s)
# Preserve the strict manifest exposure audit. Exactly three newly approved
# exported components: two launch-only aliases, and a system-bound JobService.
# No other exported components or widened automation receiver permissions.
p=ROOT/"sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/AutomationReceiverSourceTest.kt"
s=p.read_text()
s=one(s,'setOf(".AppActivity", ".QuickSettingsTileService", ".AutomationReceiver"),',
    '''setOf(".AppActivity", ".QuickSettingsTileService", ".AutomationReceiver",
                "org.olcbox.app.SeasonalLauncherNormal347",
                "org.olcbox.app.SeasonalLauncherHoliday347",
                "org.olcbox.app.SeasonalLauncherCutoffJob347"),''')
anchor="    @Test\n    fun theReceiverReadsTheSettingBeforeAnythingElse()"
extra=r'''    @Test
    fun seasonalLauncherExposureIsPurposeLimited() {
        val text = manifest()
        val tags = startTags(text)
        val entry = tags.single { nameOf(it) == "org.olcbox.app.SeasonalLauncherEntry347" }
        assertTrue("android:exported=\"false\"" in entry)
        for (alias in listOf("org.olcbox.app.SeasonalLauncherNormal347", "org.olcbox.app.SeasonalLauncherHoliday347")) {
            val tag = tags.single { nameOf(it) == alias }
            assertTrue("android:targetActivity=\"org.olcbox.app.SeasonalLauncherEntry347\"" in tag)
            assertTrue("android:exported=\"true\"" in tag)
            val block = text.substring(text.indexOf(tag)).substringBefore("</activity-alias>")
            val actions = Regex("<action\\s+android:name=\"([^\"]+)\"").findAll(block).map { it.groupValues[1] }.toList()
            val categories = Regex("<category\\s+android:name=\"([^\"]+)\"").findAll(block).map { it.groupValues[1] }.toList()
            assertEquals(listOf("android.intent.action.MAIN"), actions)
            assertEquals(listOf("android.intent.category.LAUNCHER"), categories)
        }
        val job = tags.single { nameOf(it) == "org.olcbox.app.SeasonalLauncherCutoffJob347" }
        assertTrue("android:exported=\"true\"" in job)
        assertTrue("android:permission=\"android.permission.BIND_JOB_SERVICE\"" in job)
        assertTrue(job.trimEnd().endsWith("/>"))
        assertFalse("android.permission.SCHEDULE_EXACT_ALARM" in text || "android.permission.USE_EXACT_ALARM" in text)
    }

'''
s=one(s,anchor,extra+anchor)
p.write_text(s)

# The approved 346 management icon remains exactly 3 horizontal paths.
for file in ("obhodus_menu_updates.xml","obhodus_menu_updates_dark.xml"):
    assert 'M8 9H24 M8 16H24 M8 23H24' in (ROOT/"sharedUI/src/commonMain/composeResources/drawable"/file).read_text()
print("OBHODUS_347_SEASONAL_SOURCE PASS",hashlib.sha256(jpg).hexdigest())
