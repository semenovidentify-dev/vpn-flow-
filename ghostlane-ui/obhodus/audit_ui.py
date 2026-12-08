#!/usr/bin/env python3
"""Check materialized source/resources without compiling anything."""
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import re
root=Path(sys.argv[1])
ui="sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android="sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/"
res="androidApp/src/main/res/"
cr="sharedUI/src/commonMain/composeResources/"
def read(p): return (root/p).read_text()
def base(p): return subprocess.check_output(["git","-C",str(root),"show","HEAD:"+p],text=True)
changed=subprocess.check_output(["git","-C",str(root),"diff","--name-only"],text=True).splitlines()
allowed={
    ui+"theme/ObhodusColors.kt", android+"theme/Theme.android.kt",
    ui+"features/home/HomeScreenModel.kt", ui+"features/home/HomeScreen.kt",
    ui+"features/home/HomeScreenContent.kt",ui+"features/home/ObhodusPhase.kt",ui+"features/home/ObhodusArtwork.kt",ui+"features/home/ObhodusMotion.kt",
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusMotionTest.kt",
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusPhaseTest.kt",
    android+"activities/AndroidAppSettingsSheets.kt",android+"activities/AndroidMainScreen.kt","androidApp/src/main/AndroidManifest.xml",
    res+"values/strings.xml",res+"drawable/obhodus_monochrome.xml",
    *[res+q+"/vpnflow_theme.xml" for q in ["values","values-v31","values-night","values-night-v31"]],
    *[res+q+"/"+name+".xml" for q,name in [("drawable","vpnflow_launcher"),("drawable","vpnflow_launcher_bg"),("drawable","vpnflow_launcher_fg"),("drawable","vpnflow_qs_tile"),("drawable-v26","vpnflow_launcher"),("drawable-v33","vpnflow_launcher")]],
    *[cr+"drawable/obhodus_"+k+".xml" for k in ["connected","disconnected","setup_art"]],
}
# These are the only permitted non-artwork edits: visible brand literals.
# Test expectations stay strict, and legal disclosure remains word-for-word
# identical apart from the name.
brand_only = {
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt": [
        ('.setContentTitle("VPN Flow")', '.setContentTitle("Обходус")')
    ],
    ui+"components/VpnDisclosureScreen.kt":[("VPN Flow connects using","Обходус connects using"),("VPN Flow does not run it","Обходус does not run it")],
    ui+"features/home/TransportMismatch.kt":[("VPN Flow runs","Обходус runs")],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/components/DisclosureBlocksTest.kt":[("VPN Flow connects using","Обходус connects using")],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/TransportMismatchTest.kt":[("VPN Flow runs","Обходус runs")],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/HomeScreenModelImportLinkTest.kt":[("error: Not a VPN Flow import link","error: Not a Обходус import link")],
}
allowed.update(brand_only)
# No changes to the previously tested tile service or state handling.
tile_path="androidApp/src/main/kotlin/org/olcbox/app/QuickSettingsTileService.kt"
assert read(tile_path)==base(tile_path), "Unexpected tile logic change"
import json
from qs_tile import vector as qs_vector
original=json.loads((Path(__file__).parent/"approved_contours.json").read_text())["icon"]["dark"]
qs=read(res+"drawable/vpnflow_qs_tile.xml")
assert qs==qs_vector(original)
ns="{http://schemas.android.com/apk/res/android}"
v=ET.fromstring(qs)
assert v.get(ns+"width")=="24dp" and v.get(ns+"height")=="24dp"
g=v.find("group")
assert g.get(ns+"scaleX")==g.get(ns+"scaleY")=="1.2"
assert g.find("path").get(ns+"pathData")==original
assert g.find("path").get(ns+"fillType")=="evenOdd"
for name in ["obhodus_qs_on","obhodus_qs_enable","obhodus_qs_disable"]:
    assert not (root/(res+"drawable/"+name+".xml")).exists()
for p,pairs in brand_only.items():
    expected=base(p)
    for old,new in pairs:
        assert expected.count(old)==1,(p,old)
        expected=expected.replace(old,new,1)
    assert read(p)==expected,("unexpected non-brand change",p)
assert changed, "Empty rebrand"
for p in changed:
    assert p in allowed or re.fullmatch(re.escape(cr)+r"values[^/]*/strings\.xml",p),p
    if p.endswith(".xml"): ET.fromstring(read(p))
    if p.endswith(".kt"):
        imports=re.findall(r"(?m)^import (.*)$",read(p))
        assert len(imports)==len(set(imports)), "Duplicate import: "+p
theme=read(android+"theme/Theme.android.kt")
assert "if (dark) ObhodusDark else ObhodusLight" in theme
assert "isSystemInDarkTheme()" in theme
assert "dynamicLightColorScheme" not in theme and "dynamicDarkColorScheme" not in theme
for q in ["values","values-v31","values-night","values-night-v31"]:
    assert "@android:color/system_" not in read(res+q+"/vpnflow_theme.xml")
manifest="androidApp/src/main/AndroidManifest.xml"
assert read(manifest)==base(manifest).replace('android:label="VPN Flow"','android:label="Обходус"')
model=ui+"features/home/HomeScreenModel.kt"
s=read(model)
assert s.replace(",\n    val presentationStopping: Boolean = false","",1).replace("}.copy(presentationStopping = status == VpnStatus.Stopping)","}",1)==base(model), "Unexpected state-model change"
home=read(ui+"features/home/HomeScreenContent.kt")
assert "val connected = phase == ObhodusPhase.Connected" in home
assert "ObhodusArtwork(phase = phase, session = motionSession, revision = motionRevision," in home
assert "Modifier.size(buttonSize + 22.dp)" in home
assert ".semantics { stateDescription = technical }" in home
assert ".clickable(interactionSource = remember { MutableInteractionSource() }, indication = null," in home
assert "enabled = !blocked, onClickLabel = label, role = Role.Button, onClick = onPrimaryAction)" in home
assert "FlowPowerButton(label, busy, connected, !blocked, onClick = onPrimaryAction)" in home
assert "val onPrimaryAction: () -> Unit" in home
assert "Text(technical," not in home
assert 'Text(if (active) value() else " ",' in home
artwork=read(ui+"features/home/ObhodusArtwork.kt")
assert "connectedStatic = phase == ObhodusPhase.Connected" in artwork
assert "if (kind == ObhodusMotionKind.Static) 0f else frame.floatValue" in artwork
assert artwork.count("Canvas(modifier)") == 1
assert "painterResource(" not in artwork and "Image(" not in artwork
assert "drawPath(head,White)" in artwork and "drawPath(head,Ink,style=contour)" in artwork
assert "entryWait" in artwork and "lastWaiting" in artwork
assert "val bodyBottom = minOf" in artwork
assert "private val roundedBodyCut = path(" in artwork
assert "clipPath(roundedBodyCut)" in artwork
head=re.search(r'private val head = path\("([^"]+)"\)',artwork).group(1)
for p in ["drawable/vpnflow_launcher.xml","drawable/vpnflow_launcher_fg.xml"]:
    icon=read(res+p)
    assert head in icon and "android:strokeWidth" in icon and "clip-path" in icon
    assert 'android:translateX="-5" android:translateY="-19"' in icon
    assert "M205 94 L216 67 M229 111 L249 90 M246 136 L272 123" in icon
assert "onClick" not in artwork
power=home.split("private fun FlowPowerButton(",1)[1].split("\n}",1)[0]
assert "animateFloatAsState" not in power and "graphicsLayer" not in power
assert "obhodus-press" not in home
assert "onClick = onClick, enabled = enabled" in power
assert "showServers" not in home
assert "if (empty) callbacks.onAddClick()" in home
assert "val serverScrollScope = rememberCoroutineScope()" in home
assert "if (chrome.showAppSettingsButton) callbacks.onSettingsClick()" in home
assert "else serverScrollScope.launch { scrollState.animateScrollTo(scrollState.maxValue) }" in home
assert "verticalArrangement = if (chrome.showAppSettingsButton) Arrangement.Center" in home
assert "if (!chrome.showAppSettingsButton) Column(" in home
assert "Image(painterResource(Res.drawable.obhodus_setup_art)" in home
assert "val status = if (empty) stringResource(Res.string.obhodus_setup)" in home
assert "lastMotion = motionSession.begin(lastMotion)" in home
assert "motionSession.cancel()" in home
assert "callbacks.onActionClick()" in home
assert "delay(34L)" in artwork and "withFrameNanos" in artwork
assert "MotionDurationScale" in artwork and "Lifecycle.State.RESUMED" in artwork
assert "LocalFlowHomeVisible.current" in artwork
assert "WebView" not in artwork
motion=read(ui+"features/home/ObhodusMotion.kt")
assert "Barrier(1600, 920), Portal(1600, 1050), Stamp(1200, 1100), PixelSwipe(1400, 1250), Error451(1600, 1250)" in motion
assert "ObhodusScenario.entries.size" in motion and "random.nextInt(count - 1)" in motion
assert "private val errorDigits = path(" in artwork
assert "PathFillType.EvenOdd" in artwork
assert "private val errorCaption = path(" in artwork
assert "ObhodusScenario.PixelSwipe" in artwork and "ObhodusScenario.Error451" in artwork
assert "ObhodusScenario.Transform" not in artwork and "barJoin" not in artwork
assert "private val pixelHandOuter = path(" in artwork
assert "fingerX = 302f - 84f*enter + barrierX" in artwork
assert "translate(left=barrierX, top=barrierY)" in artwork
assert "postAlpha = barrierAlpha" in artwork
assert "if (!stampPaws && hand > 0f && catY < 40f)" in artwork
assert "if (stampPaws && stampPawAlpha > 0f)" in artwork
assert "62f+11f*stampGrip else 213f-11f*stampGrip" in artwork
assert "176f + (32f + paperY)*stampGrip" in artwork
assert "maxOf(paperAlpha, obhodusEase(t,0,140))" in artwork
# Conservative path bounds including the outline, sampled across the entire grip.
for frame in range(101):
    grip = frame / 100
    left_right = 62 + 11*grip + 45 + 3.5
    right_left = 213 - 11*grip - 3.5
    assert left_right < 124 - .7 and right_left > 124 + 73 + .7
# At rest paws are below the heading and overlap the two paper edges.
assert 208 - 7 - 3.5 > 187 + 8 + .7
assert 73 < 99 < 73 + 45 and 202 < 221 < 202 + 45
assert "Size(26f,20f),alpha=paperAlpha" not in artwork
assert "drawPath(paw,White,alpha=stampPawAlpha)" in artwork
assert "noImmediateRepeatsAndAllFiveScenarios" in read("sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusMotionTest.kt")
assert "old != ObhodusPhase.Connected && continuouslyVisible" in motion
assert "HomeNotice(chrome, callbacks, below = true)" in home
settings=read(android+"activities/AndroidAppSettingsSheets.kt")
assert "ОДОБРЕНО РОСКОМОБХОДОМ" in settings
assert "route == AppSettingsRoute.Hub || route == AppSettingsRoute.ConnectionSettings" in settings
main_path=android+"activities/AndroidMainScreen.kt"
main=read(main_path)
from settings_host import patch_settings_host
assert main == patch_settings_host(base(main_path)), "Unexpected settings host change"
assert "serverContent = {" in main
assert main.count("Text(stringResource(Res.string.settings_title)") == 1
assert "sharedSettingsTitleVisible" in main and "val sharedSettingsTravelPx" in main
assert "Text(stringResource(Res.string.flow_add_server)" not in main
assert "Icon(Icons.Default.Add" in main
assert "text = stringResource(Res.string.settings_title)" not in settings
assert "onLocationSelected" in main and "locationViewModel.deleteLocation" in main
assert "title = { Text(stringResource(Res.string.obhodus_remove_server)) }" in main
assert "text = { Text(locationDisplayParts(item).second.ifBlank { item.fullName }" in main
assert "Text(stringResource(Res.string.obhodus_keep_server), color = scheme.onSurfaceVariant)" in main
assert "Res.string.remove_location_body" not in main
assert "android.os.Build.VERSION.SDK_INT >= 31" in main
assert "if (!isAppSettingsOpen || settingsMoving || glassBackdrop)" in main
assert "LocalFlowHomeVisible provides !isAppSettingsOpen" in main
assert "(step * 5).dp.toPx()" in main and "renderEffect = blurSteps[step]" in main
assert "glassBackdrop = glassBackdrop" in main
assert "color = MaterialTheme.colorScheme.background.copy(alpha = if (glassBackdrop) 0.78f else 1f)" in settings
assert "containerColor = scheme.surfaceContainerLow.copy(alpha = 0.90f)" in settings
assert ".background(scheme.secondaryContainer.copy(alpha = 0.90f))" in main
assert "performHapticFeedback" in main and "hapticOnOpen" in main
assert "viewport - 128.dp.toPx()" in main
assert "stiffness = 720f" in main
assert "opening && commit && !hapticSent" in main
assert main.count("translationY = sharedSettingsTravelPx * settingsFraction.floatValue.coerceIn(0f,1f)") == 2
assert "sheetProgress" not in main
assert "val sharedSettingsTravelPx" in main
# Move the open title 16dp up, compensate travel by 16dp so the
# closed title stays at its original position. Both layers share travel.
assert "sharedTitleTopInset - with(sharedTitleDensity) { 56.dp.toPx() }" in main
assert "Modifier.align(Alignment.TopCenter).statusBarsPadding().padding(top = 10.dp)" in main
assert settings.count("Spacer(Modifier.fillMaxWidth().height(48.dp))") >= 2
assert "Box(Modifier.fillMaxWidth().padding(top = 6.dp, bottom = 8.dp), contentAlignment = Alignment.Center)" in settings
assert 'text = "ОДОБРЕНО РОСКОМОБХОДОМ"' in settings
for f in [i/100 for i in range(101)]:
    old_travel = 700 - 72
    new_travel = 700 - 56
    assert abs((10 + new_travel*f) - (26 + old_travel*f) + 16*(1-f)) < 1e-8
    assert abs((10 + new_travel*f) - new_travel*f - 10) < 1e-8
assert "scaleX = .58f + .12f * early + .30f * late" in main
assert "VIRTUAL_KEY" not in main
assert settings.count("serverContent()") == 3  # two slots and guarded forwarding lambda
assert "serverContent = { if (directSettings) serverContent() }" in settings
for q in ["values","values-ru","values-zh","values-fa"]:
    data=ET.fromstring(read(cr+q+"/strings.xml"))
    d={el.attrib.get("name"):el.text for el in data if el.tag=="string"}
    for k in ["obhodus_on","obhodus_off","obhodus_starting","obhodus_stopping","obhodus_failed","obhodus_reconnecting","obhodus_technical_stopping","obhodus_technical_reconnecting","obhodus_routes_summary","obhodus_apps_summary","obhodus_setup","obhodus_remove_server","obhodus_keep_server"]:
        assert d.get(k), (q,k)
    # Notification branding follows the main screen. Preserve error/hold messages.
    for key,source in [("notification_vpn_connected","obhodus_on"),
                       ("notification_connecting","obhodus_starting"),
                       ("notification_reconnecting","obhodus_reconnecting")]:
        assert d.get(key)==d[source],(q,key)
    assert d.get("notification_stop")=={"values":"Disconnect","values-ru":"Отключить","values-zh":"断开连接","values-fa":"قطع اتصال"}[q]
    for key in ["notification_proxy_connected","notification_holding","notification_waiting_network","notification_lists_not_applied","notification_connection_failed"]:
        before=ET.fromstring(base(cr+q+"/strings.xml")).find("string[@name='"+key+"']")
        assert before is not None and d.get(key)==before.text,(q,key)
    # Ensure no locale loses existing strings or lacks any newly added keys.
    english=ET.fromstring(read(cr+"values/strings.xml"))
    english_keys={el.attrib.get("name") for el in english if el.tag=="string"}
    assert english_keys <= d.keys(), (q,english_keys-d.keys())
    for k in ["status_connected","status_not_connected","status_connecting","notification_tunnel_error"]:
        before=ET.fromstring(base(cr+q+"/strings.xml")).find("string[@name='"+k+"']")
        assert before is not None and d.get(k)==before.text,(q,k)
def luminance(rgb):
    rgb=[int(rgb[i:i+2],16)/255 for i in [0,2,4]]
    return sum(c*w for c,w in zip([(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for v in rgb],[.2126,.7152,.0722]))
for a,b in [("111318","C6FF4D"),("111318","E8E6FF"),("111318","F5F5F4"),("53545B","F5F5F4"),("405800","F5F5F4"),("FFFFFF","405800"),("C5C6CC","111318"),("F5F5F4","111318")]:
    x,y=sorted([luminance(a),luminance(b)])
    contrast=(y+.05)/(x+.05)
    assert contrast>=4.5,(a,b,contrast)
    print("CONTRAST",a,b,round(contrast,2))
print("OBHODUS_SOURCE_AUDIT PASS",len(changed),"presentation/resource files only; no compilation")
