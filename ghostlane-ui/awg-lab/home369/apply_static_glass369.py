#!/usr/bin/env python3
"""Static artwork in all new-home states; pre-feathered photo and contrast glass tint."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home"
p=root/'HomeScreenContent.kt';s=p.read_text();here=Path(__file__).parent

def edit(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a));s=s.replace(a,b,1)
edit('import multiplatform_app.sharedui.generated.resources.obhodus_photo_home_368\n','import multiplatform_app.sharedui.generated.resources.obhodus_photo_home_369\nimport multiplatform_app.sharedui.generated.resources.obhodus_settings_frost_369\n')
a=s.index('    val photoSky368=');b=s.index('    Scaffold(',a)
s=s[:a]+'''    val photoSky368=if(routes==null)scheme.background else if(connected){
        Color(PhotoSkyTop369)
    }else Color(PhotoSkyTopMuted369)
    val photoSkyBottom368=if(routes==null)scheme.background else if(connected){
        Color(PhotoSkyBottom369)
    }else Color(PhotoSkyBottomMuted369)
'''+s[b:]
# Gear remains gray, but select a dark/light gray against the actual sky rather
# than the unrelated light/dark app surface. Both preserve icon contrast.
edit('''                        tint = obhodusSettingsIconColor().let { if (gearPressed.value) it.copy(alpha = it.alpha * .75f) else it },''','''                        tint = (if(routes==null)obhodusSettingsIconColor() else if(photoSky368.luminance()>=.20f)Color(0xFF25282D) else Color(0xFFE7E9ED)).let { if (gearPressed.value) it.copy(alpha = it.alpha * .75f) else it },''')
edit('''Row(Modifier.background(Brush.verticalGradient(listOf(photoSky368,photoSkyBottom368))).pkTopBarsPadding()''','''Row(Modifier.background(photoSky368).pkTopBarsPadding()''')
a=s.index('    val photoSky368=');b=s.index('        if(routes!=null)',a);head=s[a:b]
assert head.count('Spacer(Modifier.fillMaxWidth().navigationBarsPadding().height(16.dp))')==1
s=s[:a]+head.replace('Spacer(Modifier.fillMaxWidth().navigationBarsPadding().height(16.dp))','Spacer(Modifier.fillMaxWidth().background(photoSkyBottom368).navigationBarsPadding().height(16.dp))')+s[b:]
edit('''Layout(modifier=Modifier.fillMaxWidth().verticalScroll(scrollState),content={''','''Layout(modifier=Modifier.fillMaxWidth().background(
                    Brush.verticalGradient(listOf(photoSky368,photoSkyBottom368))).verticalScroll(scrollState),content={''')
edit('''BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth()
                        .background(Brush.verticalGradient(listOf(photoSkyBottom368,photoSky368))),''','''BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth(),''')
a=s.index('                        ObhodusArtwork(phase=phase,session=motionSession,revision=motionRevision,',s.index('                Layout(modifier='))
b=s.index('                    }\n                    val panelShape',a)
s=s[:a]+'''                        // No motion composable, playback or animation state on the
                        // new Android home, including connecting, stopping and error.
                        Image(painterResource(Res.drawable.obhodus_photo_home_369),
                            contentDescription=null,modifier=Modifier.fillMaxWidth().height(photoHeight),
                            contentScale=ContentScale.Fit,
                            colorFilter=if(connected)null else neutral)
'''+s[b:]
edit('''                    val panelInk=scheme.onSurface
                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp)
                        .clip(panelShape)
                        .background(Brush.verticalGradient(listOf(scheme.surface.copy(alpha=.82f),scheme.surface.copy(alpha=.94f))))
                        .border(1.dp,scheme.outlineVariant.copy(alpha=.68f),panelShape)''','''                    val panelInk=Color.White
                    Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp).clip(panelShape)) {
                        // Same preblurred asset as settings, cropped to the low glass
                        // plate. No live blur, alpha layer animation or extra timer.
                        val frostNeutral=remember{ColorFilter.colorMatrix(ColorMatrix().apply{setToSaturation(0.13f)})}
                        Image(painterResource(Res.drawable.obhodus_settings_frost_369),contentDescription=null,
                            modifier=Modifier.matchParentSize(),contentScale=ContentScale.Crop,
                            alignment=Alignment.BottomCenter,colorFilter=if(connected)null else frostNeutral)
                    Column(Modifier.fillMaxWidth()
                        .background(Brush.verticalGradient(listOf(Color(0xFF163447).copy(alpha=.70f),Color(0xFF142F41).copy(alpha=.82f))))
                        .border(1.dp,Brush.verticalGradient(listOf(Color.White.copy(alpha=.72f),Color.White.copy(alpha=.30f))),panelShape)''')
# Avoid duplicate legacy motion paths on the new photo home. Existing fallback
# retains its original implementation; it is not the Android adaptive route.
a=s.index('                Layout(modifier=');b=s.index('        } else {\n        BoxWithConstraints',a);part=s[a:b]
old='''                            onRouteStart={
                                motionSession.cancel()
                                lastMotion=motionSession.begin(lastMotion)
                                motionRevision++
                            })'''
assert part.count(old)==1
part=part.replace(old,'                            onRouteStart={})')
anchor='''                            onRouteStart={})
                    }
                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth(),
'''
assert part.count(anchor)==1
part=part.replace(anchor,'''                            onRouteStart={})
                    }
                    }
                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth(),
''')

part=part.replace('if(connected)ObhodusLime else scheme.onSurfaceVariant.copy(alpha=.60f)','if(connected)ObhodusLime else Color.White.copy(alpha=.72f)')
# For a compact-height fallback preserve entire image via Fit; the neutral sky
# continues around the art. No sign or cat clipping is introduced.
# The adaptive CTA already owns stop/cancel; never draw the previous generic
# secondary Disconnect action under it. The fallback (outside part) is unchanged.
secondary='''                    chrome.secondaryAction?.takeIf{awg==null}?.let { secondary ->
                        TextButton(onClick=callbacks.onSecondaryActionClick,enabled=secondary.kind!=PkActionKind.Blocked) {
                            Text(secondary.label.replaceFirstChar{it.titlecase()})
                        }
                    }
'''
assert part.count(secondary)==1
part=part.replace(secondary,'')
# The adaptive CTA already explains system-managed / room-full states. Do
# not repeat unrelated legacy RTC room copy under a valid Wi-Fi action.
notice='''                    } else HomeNotice(chrome,callbacks,below=true)
                    if(blocked)Text(chrome.statusMeta(),modifier=Modifier.padding(horizontal=20.dp),
                        textAlign=TextAlign.Center,color=scheme.onSurfaceVariant)
'''
assert part.count(notice)==1
part=part.replace(notice,'''                    } else if(!blocked&&!(adaptive369?.route==AdaptiveRoute369.Wifi&&chrome.action.kind==PkActionKind.Blocked))
                        HomeNotice(chrome,callbacks,below=true)
''')
s=s[:a]+part+s[b:]
edit('maxWidth*(643f/488f)','maxWidth*PhotoHeightPerWidth369')
edit('(w*643f/488f).toInt()','(w*PhotoHeightPerWidth369).toInt()')
p.write_text(s)
(root/'PhotoPalette369.kt').write_bytes((here/'PhotoPalette369.kt').read_bytes())
assets=Path(sys.argv[1])/"sharedUI/src/commonMain/composeResources/drawable"
(assets/'obhodus_photo_home_369.png').write_bytes((here/'obhodus_photo_home_369.png').read_bytes())
# The .8 JPEG is no longer referenced by the integrated .9 photo home.
# Retain the checked-in source artwork for provenance; remove only effective APK copy.
old_asset=assets/'obhodus_photo_home_368.jpg'
if old_asset.exists():old_asset.unlink()
print('STATIC_GLASS_369_NO_MOTION_APPLIED')
