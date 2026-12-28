#!/usr/bin/env python3
import pathlib,sys
root=pathlib.Path(sys.argv[1])
a=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt"
s=a.read_text()
old="                YoutubeExperimentSettingsCard353(youtubeSettings)\n            }"
new=old+"\n            Spacer(Modifier.height(24.dp))\n            AwgSettingsCardLab()"
assert s.count(old)==1
s=s.replace(old,new,1)
old="            youtubeSettings?.let { YoutubeExperimentSettingsCard353(it) }"
assert s.count(old)==1
a.write_text(s.replace(old,old+"\n            AwgSettingsCardLab()",1))
manifest=root/"androidApp/src/main/AndroidManifest.xml"
s=manifest.read_text()
anchor="        <!--\n            Start, stop and toggle for automation apps"
assert s.count(anchor)==1
add=""
for mode,label,icon in [("Wifi","Wi-Fi","obhodus_qs_wifi_lab"),("Lte","LTE","obhodus_qs_lte_lab")]:
 add+=f"""        <service
            android:name="org.olcbox.app.vpn.service.engine.Obhodus{mode}TileLab"
            android:label="Обходус {label}"
            android:icon="@drawable/{icon}"
            android:permission="android.permission.BIND_QUICK_SETTINGS_TILE"
            android:exported="true">
            <intent-filter>
                <action android:name="android.service.quicksettings.action.QS_TILE" />
            </intent-filter>
            <meta-data android:name="android.service.quicksettings.TOGGLEABLE_TILE" android:value="true" />
        </service>

"""
manifest.write_text(s.replace(anchor,add+anchor,1))
test=root/"sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/AutomationReceiverSourceTest.kt"
s=test.read_text()
old='setOf(".AppActivity", ".QuickSettingsTileService",'
assert s.count(old)==1
s=s.replace(old,old+'\n                "org.olcbox.app.vpn.service.engine.ObhodusWifiTileLab",\n                "org.olcbox.app.vpn.service.engine.ObhodusLteTileLab",',1)
needle="    @Test\n    fun seasonalLauncherExposureIsPurposeLimited()"
assert s.count(needle)==1
s=s.replace(needle,'''    @Test
    fun awgAndRtcTilesRequirePlatformBindingPermission() {
        val tags=startTags(manifest())
        for(mode in listOf("Wifi","Lte")){
            val tag=tags.single{nameOf(it)=="org.olcbox.app.vpn.service.engine.Obhodus"+mode+"TileLab"}
            assertTrue("android:permission=\\"android.permission.BIND_QUICK_SETTINGS_TILE\\"" in tag)
        }
    }

'''+needle,1)
test.write_text(s)
proguard=root/"androidApp/proguard-rules.pro"
with proguard.open("a") as f:f.write("""
# Exact JNI and reflection boundaries for separately versioned AWG engine.
-keep class org.olcbox.app.awglab.AwgAndroidNative { *; }
-keep class org.olcbox.app.awglab.AwgAndroidNative$* { *; }
-keep class org.olcbox.app.awglab.AwgAndroidBackendLab { *; }
""")
print("AWG_EXPLICIT_UI_AND_PLATFORM_TILE_PATCH_PASS")
