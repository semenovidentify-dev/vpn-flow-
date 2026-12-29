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
one('Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp).clip(panelShape)) {',
    'Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp).clip(panelShape)\n'
    '                        .background(photoSkyBottom368.copy(alpha=.76f))) {\n'
    '                        PortalGlass371(portalFrame371,Modifier.fillMaxWidth().height(25.dp).align(Alignment.TopCenter))')
one('.background(Brush.verticalGradient(listOf(Color(0xFF163447).copy(alpha=.70f),Color(0xFF142F41).copy(alpha=.82f))))',
    '.background(Brush.verticalGradient(listOf(Color(0xFF25424B).copy(alpha=.35f),Color(0xFF1E3641).copy(alpha=.52f),Color(0xFF1B3039).copy(alpha=.60f))))')
one('.border(1.dp,Brush.verticalGradient(listOf(Color.White.copy(alpha=.72f),Color.White.copy(alpha=.30f))),panelShape)\n'
    '                        .padding(12.dp),\n'
    '                        verticalArrangement=Arrangement.spacedBy(12.dp))',
    '.border(1.dp,Brush.verticalGradient(listOf(Color.White.copy(alpha=.45f),Color.White.copy(alpha=.13f),Color.White.copy(alpha=.22f))),panelShape)\n'
    '                        .padding(14.dp),\n'
    '                        verticalArrangement=Arrangement.spacedBy(14.dp))')
# User's real .9 failed LTE screenshot proved variable footer under CTA
# moves the action up. Keep details/notice reachable in the existing glass
# status header, never append captions/buttons below the primary.
one('    val failed = !empty && phase == ObhodusPhase.Failed\n    val errorText = if (failed) chrome.notice ?: chrome.statusMeta() else ""',
    '    val failed = (routes!=null||!empty) && phase == ObhodusPhase.Failed\n'
    '    val adaptiveNotice371=routes!=null&&!blocked&&!(adaptive369?.route==AdaptiveRoute369.Wifi&&chrome.action.kind==PkActionKind.Blocked)&&chrome.notice!=null\n'
    '    val detailsAvailable371=failed||adaptiveNotice371\n'
    '    val errorText=if(failed)chrome.notice?:chrome.statusMeta() else if(adaptiveNotice371)chrome.notice.orEmpty() else ""')
one('    if (details && failed) {','    if (details && detailsAvailable371) {')
one('            text = { Text(errorText.ifBlank { stringResource(Res.string.obhodus_pdf_error_help) }) },\n            confirmButton',
    '            text = { Text(errorText.ifBlank { stringResource(Res.string.obhodus_pdf_error_help) }) },\n'
    '            dismissButton = if(adaptiveNotice371&&chrome.noticeDismissible) ({\n'
    '                TextButton(onClick={ callbacks.onDismissNotice();details=false }) { Text("Скрыть") }\n'
    '            }) else null,\n'
    '            confirmButton')
a=s.index('                        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,',s.index('                    val panelInk=Color.White'))
b=s.index('                        val rtcConfigured=',a)
s=s[:a]+"""                        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,
                            horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                            Box(Modifier.size(9.dp).clip(CircleShape)
                                .background(if(connected)ObhodusLime else Color.White.copy(alpha=.72f)))
                            Text(if(failed)"Не удалось подключиться" else technical,modifier=Modifier.weight(1f)
                                .then(if(connected&&detailsAvailable371)Modifier.clickable(onClick={details=true})
                                    .semantics{contentDescription="Подробности"} else Modifier),
                                style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Bold),
                                color=panelInk)
                            if(connected) Text(chrome.statusValue(),style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Medium),
                                color=panelInk)
                            else if(detailsAvailable371) TextButton(onClick={details=true},
                                contentPadding=androidx.compose.foundation.layout.PaddingValues(horizontal=4.dp),
                                modifier=Modifier.heightIn(min=48.dp)) {
                                Text(stringResource(Res.string.obhodus_pdf_details),color=panelInk,
                                    style=MaterialTheme.typography.labelLarge)
                            }
                        }
"""+s[b:]
a=s.index('                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth(),',s.index('                    val panelInk=Color.White'))
b=s.index('                }) { measurables,constraints ->',a)
s=s[:a]+s[b:]
one('                    check(measurables.size==3)','                    check(measurables.size==2)')
one('                    val footer=measurables[2].measure(natural)\n','')
one('val geometry=lowerPanelGeometry369(viewport.roundToPx(),ideal,panel.height,footer.height,25.dp.roundToPx())',
    'val geometry=lowerPanelGeometry369(viewport.roundToPx(),ideal,panel.height,0,25.dp.roundToPx())')
one('                        footer.placeRelative((constraints.maxWidth-footer.width)/2,geometry.footerY)\n','')
# User requested a single active-state status above the primary, with only
# "Отключить" centered in the active CTA. Route comes from existing ACTIVE
# globally-confirmed owner choice, never selected/current physical network.
a=s.index('private fun FlowHome(')
b=s.index('private fun LegacyFlowHome(',a)
part=s[a:b]
needle='    val connected = phase == ObhodusPhase.Connected'
assert part.count(needle)==1
part=part.replace(needle,needle+'\n'
    '    val connectedRoute371=if(connected&&!blocked&&adaptive369?.active==true)when(adaptive369?.route){\n'
    '        AdaptiveRoute369.Wifi->"Wi-Fi"\n'
    '        AdaptiveRoute369.Lte->"LTE"\n'
    '        else->null\n'
    '    }else null\n'
    '    val panelTechnical371=if(connectedRoute371!=null)"$technical · $connectedRoute371" else technical')
s=s[:a]+part+s[b:]
one('Text(if(failed)"Не удалось подключиться" else technical,modifier=Modifier.weight(1f)',
    'Text(if(failed)"Не удалось подключиться" else panelTechnical371,modifier=Modifier.weight(1f)')
one('choice.active->"Подключено"+(if(routeName.isNotEmpty())" · $routeName"else"")',
    'choice.active->""')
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
 for asset_key,digest_key in [('asset','sha256'),('glass_asset','glass_sha256')]:
  src=here/row[asset_key]
  assert hashlib.sha256(src.read_bytes()).hexdigest()==row[digest_key]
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
# User requested directional right-side slide and opacity/blur only on the
# outgoing Home. Full-width gesture position; settings stay fully opaque.
a='import androidx.compose.ui.graphics.graphicsLayer\n'
assert ms.count(a)==1
ms=ms.replace(a,a+'import androidx.compose.ui.draw.clipToBounds\n')
a='    Box(Modifier.fillMaxSize().onGloballyPositioned{rootBounds369.value=it.boundsInRoot()}.pointerInput(Unit) {'
assert ms.count(a)==1
ms=ms.replace(a,'    Box(Modifier.fillMaxSize().clipToBounds().background(MaterialTheme.colorScheme.background).onGloballyPositioned{rootBounds369.value=it.boundsInRoot()}.pointerInput(Unit) {')
a='        Modifier.fillMaxSize()\n            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)'
assert ms.count(a)==1
ms=ms.replace(a, """        Modifier.fillMaxSize().graphicsLayer {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsMotion371(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31)
            alpha=motion.homeAlpha
            clip=true
            renderEffect=if(motion.homeBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.homeBlurPx,motion.homeBlurPx) else null
        }
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)""")
a=ms.index('        Box(Modifier.fillMaxSize().graphicsLayer {\n            // The frosted edge')
b=ms.index('        }) {\n        AppSettingsSheet(',a)
ms=ms[:a]+"""        Box(Modifier.fillMaxSize().graphicsLayer {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsMotion371(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31)
            translationX=motion.translationPx
            alpha=1f
            clip=true
            // Never blur the incoming text or reveal ghosted home through it.
            renderEffect=null
"""+ms[b:]
main.write_text(ms)
settings=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt'
ss=settings.read_text();line='import multiplatform_app.sharedui.generated.resources.obhodus_settings_frost_369\n'
assert ss.count(line)==1 and ss.count('obhodus_settings_frost_369')==1
settings.write_text(ss.replace(line,''))
# Copy-only correction: the disabled import requires disconnecting the VPN,
# not disabling physical Wi-Fi. Preserve the existing permission/edit gate.
awg=main.parent/'AwgSettingsCardLab.kt'
awgs=awg.read_text()
oldHint='Отключите Wi-Fi на главном экране, чтобы изменить ключ.'
assert awgs.count(oldHint)==1
awg.write_text(awgs.replace(oldHint,'Отключите VPN, чтобы заменить ключ.'))
# User-approved read-only GitHub token creation prefill, no actual secret.
updater=main.parent/'AwgUpdateSectionRc.kt'
us=updater.read_text()
oldUrl='https://github.com/settings/personal-access-tokens/new'
assert us.count(oldUrl)==1
updater.write_text(us.replace(oldUrl,oldUrl+'?name=Obhodus+Updates&target_name=semenovidentify-dev&expires_in=365&contents=read'))


for obsolete in ('obhodus_photo_home_369.png','obhodus_settings_frost_369.jpg'):
 old=assets/obsolete
 assert old.exists();old.unlink()
print('AWG371_EXACT_REGISTERED_PORTAL_STILLS_APPLIED')
