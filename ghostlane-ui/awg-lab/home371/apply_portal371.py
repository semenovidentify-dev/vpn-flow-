#!/usr/bin/env python3
"""Visual-only overlay after exact .10 UX; no network/service edits."""
from pathlib import Path
import sys,hashlib,json
root=Path(sys.argv[1])/'sharedUI/src/commonMain'
home=root/'kotlin/org/olcbox/app/ui/features/home'
p=home/'HomeScreenContent.kt';s=p.read_text();here=Path(__file__).parent
def one(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
one('import multiplatform_app.sharedui.generated.resources.obhodus_photo_home_369\n','')
a=s.index('    val photoSky368=');b=s.index('    Scaffold(',a)
s=s[:a]+'''    val portalFrame371=if(routes==null)PortalFrame371.Off else rememberPortalFrame371(phase,blocked)
    val portalPalette371=portalPalette371(portalFrame371)
    // Match the exact feathered edges; no colour filter can distort the sunny
    // or fog photographs. Palette uses the same bounded crossfade duration.
    val sky371 by animateColorAsState(Color(portalPalette371.first),tween(220),label="PortalSky371")
    val grass371 by animateColorAsState(Color(portalPalette371.second),tween(220),label="PortalGround371")
    val photoSky368=if(routes==null)scheme.background else sky371
    val photoSkyBottom368=if(routes==null)scheme.background else grass371
'''+s[b:]
a=s.index('                        val photoHeight=minOf');b=s.index('                    }\n                    val panelShape',a)
s=s[:a]+'''                        // Five registered stills, no video, loop, native stage
                        // guess or progress text. Fit protects the ring and paw.
                        val photoHeight=minOf(maxHeight,maxWidth*PortalArtworkHeightPerWidth371)
                        PortalArtwork371(portalFrame371,phase,blocked,
                            Modifier.fillMaxWidth().height(photoHeight))
'''+s[b:]
# Same low panel and contrast as .10; sample only the new palette and do
# not package an old background or decode/blur another image.
one('import multiplatform_app.sharedui.generated.resources.obhodus_settings_frost_369\n','')
a=s.index('                        // Same preblurred asset');b=s.index('                    Column(Modifier.fillMaxWidth()',a)
s=s[:a]+s[b:]
one('Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp).clip(panelShape)) {','Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp).clip(panelShape)\n                        .background(Brush.verticalGradient(listOf(photoSky368,photoSkyBottom368)))) {')
# Keep previous .10 minimum art geometry to prioritize the full CTA at large fonts.
assert 'val ideal=(w*PhotoHeightPerWidth369).toInt().coerceAtLeast(1)' in s
# Actual Android test observed a coalesced horizontal drag firing Configure.
# Keep existing role/semantics/clickable and reject drag before its Main pass.
one('.semantics{contentDescription=label;stateDescription=subtitle}\n        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,onClick={',
    '.semantics{contentDescription=label;stateDescription=subtitle}\n        .rejectPrimaryDrags371(enabled)\n        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,onClick={')
p.write_text(s)
receipt=json.loads((here/'portal371-receipt.json').read_text())
for name in ['PortalTimeline371.kt','PortalArtwork371.kt','PortalPalette371.kt','PrimaryTapGuard371.kt']:
 (home/name).write_bytes((here/name).read_bytes())
assets=root/'composeResources/drawable'
for row in receipt['frames']:
 src=here/row['asset']
 assert hashlib.sha256(src.read_bytes()).hexdigest()==row['sha256']
 (assets/src.name).write_bytes(src.read_bytes())
# The portal session must survive the existing Android Home composition being
# removed while full-screen settings are shown. No network object is modified.
main=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
ms=main.read_text()
a='    var isAppSettingsOpen by remember { mutableStateOf(false) }'
assert ms.count(a)==1
ms=ms.replace(a,a+"""
    val portalSession371=remember { org.olcbox.app.ui.features.home.PortalSession371() }
    LaunchedEffect(isAppSettingsOpen) { if(isAppSettingsOpen)portalSession371.hide() }
""".rstrip())
a='        LocalFlowHomeVisible provides !isAppSettingsOpen,'
assert ms.count(a)==1
ms=ms.replace(a,a+'\n        org.olcbox.app.ui.features.home.LocalPortalSession371 provides portalSession371,')
main.write_text(ms)
settings=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt'
ss=settings.read_text();line='import multiplatform_app.sharedui.generated.resources.obhodus_settings_frost_369\n'
assert ss.count(line)==1 and ss.count('obhodus_settings_frost_369')==1
settings.write_text(ss.replace(line,''))
for obsolete in ('obhodus_photo_home_369.png','obhodus_settings_frost_369.jpg'):
 old=assets/obsolete
 assert old.exists();old.unlink()
print('AWG371_EXACT_REGISTERED_PORTAL_STILLS_APPLIED')
