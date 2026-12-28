#!/usr/bin/env python3
"""36.0.8 approved photo-home, native accessible controls and reused motion."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home"
p=root/"HomeScreenContent.kt";s=p.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:90],s.count(old))
 s=s.replace(old,new,1)
replace("import androidx.compose.ui.graphics.Color\n","import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.graphics.ColorFilter\nimport androidx.compose.ui.graphics.ColorMatrix\nimport androidx.compose.ui.graphics.luminance\nimport multiplatform_app.sharedui.generated.resources.obhodus_photo_home_368\n")
start=s.index("private fun FlowHome(")
# Native top bar remains intact; theme-aware sky behind system insets and gear.
anchor="    Scaffold(\n        modifier = modifier.fillMaxSize(),\n        containerColor = MaterialTheme.colorScheme.background,"
pos=s.index(anchor,start)
s=s[:pos]+s[pos:].replace(anchor,'''    val photoSky368=if(routes==null)scheme.background else if(connected){
        if(scheme.background.luminance()<.5f)Color(0xFF526D89) else Color(0xFF829CB7)
    }else{
        if(scheme.background.luminance()<.5f)Color(0xFF52606D) else Color(0xFF969DA4)
    }
    val photoSkyBottom368=if(routes==null)scheme.background else if(connected)Color(0xFF6D88A7) else Color(0xFF898D91)
    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = photoSky368,''',1)
# The top bar is still a native row with safe status inset, now visually
# blending into the sky instead of a separate hard color boundary.
top=s.index("            Row(Modifier.pkTopBarsPadding().fillMaxWidth()",start)
after=s.index("        bottomBar = {",top)
part=s[top:after]
part=part.replace("Row(Modifier.pkTopBarsPadding().fillMaxWidth()","Row(Modifier.background(Brush.verticalGradient(listOf(photoSky368,photoSkyBottom368))).pkTopBarsPadding().fillMaxWidth()",1)
part=part.replace(".heightIn(min = 60.dp)",".heightIn(min = if(routes!=null)48.dp else 60.dp)")
part=part.replace("Box(Modifier.size(56.dp).clickable(","Box(Modifier.size(if(routes!=null)48.dp else 56.dp).clickable(")
s=s[:top]+part+s[after:]
at=s.index("        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {",start)
end=s.index("\n    }\n}\n\n@Composable\nprivate fun LegacyFlowHome(",at)
original=s[at:end]
new='''        if(routes!=null) {
            BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
                val artWidth=maxWidth.coerceAtMost(500.dp)
                // Match the exact crop aspect ratio; no clipped sign, face or paws.
                // Narrow/short screens retain scroll rather than cropping artwork.
                val ideal=artWidth*(643f/488f)
                val reserve=if(LocalDensity.current.fontScale>1.25f)190.dp else 150.dp
                // At most a small balanced crop of sky and lower portal; the
                // sign and cat face remain on screen. Extremely short widths/heights scroll.
                val overlap=25.dp
                val artHeight=minOf(ideal,maxOf(ideal*.88f,(maxHeight-reserve+overlap).coerceAtLeast(120.dp)))
                Column(Modifier.fillMaxWidth().verticalScroll(scrollState)
                    .padding(bottom=8.dp),
                    horizontalAlignment=Alignment.CenterHorizontally) {
                    Column(Modifier.fillMaxWidth(),horizontalAlignment=Alignment.CenterHorizontally,
                        verticalArrangement=Arrangement.spacedBy(-overlap)) {
                    // The resource is only the selected photograph: no system bars,
                    // controls, gear or timer are printed into the artwork.
                    Box(Modifier.widthIn(max=500.dp).fillMaxWidth().height(artHeight),
                        contentAlignment=Alignment.Center) {
                        val neutral=remember{ColorFilter.colorMatrix(ColorMatrix().apply{setToSaturation(0.13f)})}
                        ObhodusArtwork(phase=phase,session=motionSession,revision=motionRevision,
                            modifier=Modifier.fillMaxSize().semantics{stateDescription=technical},
                            autoMotion=true, staticContent={
                                Image(painterResource(Res.drawable.obhodus_photo_home_368),
                                    contentDescription=null,modifier=Modifier.fillMaxSize(),
                                    contentScale=ContentScale.Crop,
                                    colorFilter=if(connected)null else neutral)
                            })
                    }
                    val panelShape=RoundedCornerShape(28.dp)
                    val panelInk=scheme.onSurface
                    Column(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=14.dp)
                        .clip(panelShape)
                        .background(Brush.verticalGradient(listOf(scheme.surface.copy(alpha=.82f),scheme.surface.copy(alpha=.94f))))
                        .border(1.dp,scheme.outlineVariant.copy(alpha=.68f),panelShape)
                        .padding(12.dp),
                        verticalArrangement=Arrangement.spacedBy(12.dp)) {
                        Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,
                            horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                            Box(Modifier.size(9.dp).clip(CircleShape)
                                .background(if(connected)ObhodusLime else scheme.onSurfaceVariant.copy(alpha=.60f)))
                            Text(technical,modifier=Modifier.weight(1f),
                                style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Bold),
                                color=panelInk)
                            if(connected) Text(chrome.statusValue(),style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Medium),
                                color=panelInk)
                        }
                        val rtcConfigured=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
                        HomeRoutes362(routes,rtcConfigured,
                            onConfigureRtc=routes.onConfigureWifi,
                            onRouteStart={
                                motionSession.cancel()
                                lastMotion=motionSession.begin(lastMotion)
                                motionRevision++
                            })
                        if(awg==null && routes.lte.phase==ObhodusPhase.Disconnected && (connected||busy))
                            TextButton(onClick=onPrimaryAction) { Text(displayLabel) }
                    }
                    }
                    if(failed) {
                        Text(stringResource(Res.string.obhodus_pdf_failure_caption),
                            modifier=Modifier.padding(horizontal=20.dp,vertical=6.dp),
                            textAlign=TextAlign.Center,color=scheme.onSurfaceVariant,
                            style=MaterialTheme.typography.bodyMedium)
                        TextButton(onClick={details=true},modifier=Modifier.heightIn(min=48.dp)) {
                            Text(stringResource(Res.string.obhodus_pdf_details))
                        }
                    } else HomeNotice(chrome,callbacks,below=true)
                    if(blocked)Text(chrome.statusMeta(),modifier=Modifier.padding(horizontal=20.dp),
                        textAlign=TextAlign.Center,color=scheme.onSurfaceVariant)
                    chrome.secondaryAction?.takeIf{awg==null}?.let { secondary ->
                        TextButton(onClick=callbacks.onSecondaryActionClick,enabled=secondary.kind!=PkActionKind.Blocked) {
                            Text(secondary.label.replaceFirstChar{it.titlecase()})
                        }
                    }
                }
            }
        } else {
'''+original+'''
        }'''
s=s[:at]+new+s[end:]
# The original route admission/actions and semantics remain; only visual render changes.
replace("HomeRouteCard362(wifi,route.phase,routeName,subtitle,action,enabled,accent,owned||route.available,onClick,m)",
"HomeRouteCard362(routeName,subtitle,action,enabled,accent,!owned&&route.available&&!configured,onClick,m)")
start=s.index("    BoxWithConstraints(Modifier.widthIn(max=380.dp)",s.index("private fun HomeRoutes362("))
end=s.index("\n}",start)
s=s[:start]+'''    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
        draw(false,Modifier.weight(1f));draw(true,Modifier.weight(1f))
    }'''+s[end:]
start=s.index("@Composable\nprivate fun HomeRouteCard362(")
# This terminal helper is the final declaration of the overlay.
s=s[:start]+'''@Composable
private fun HomeRouteCard362(routeName:String,subtitle:String,action:String,enabled:Boolean,accent:Boolean,showSetup:Boolean,onClick:()->Unit,modifier:Modifier){
    val scheme=MaterialTheme.colorScheme
    val tint=if(accent)ObhodusInk else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(accent)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    val shape=RoundedCornerShape(22.dp)
    Column(modifier.heightIn(min=64.dp).clip(shape).background(container)
        .border(1.dp,if(accent)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)
        .semantics{contentDescription="$action $routeName";stateDescription=subtitle}
        .clickable(enabled=enabled,role=Role.Button,onClickLabel=action,onClick=onClick)
        .padding(horizontal=7.dp,vertical=10.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
        Text(routeName,style=MaterialTheme.typography.titleLarge.copy(fontWeight=FontWeight.ExtraBold),color=tint)
        if(showSetup) Text(subtitle,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant,
            textAlign=TextAlign.Center)
    }
}
'''
p.write_text(s)
p=root/"ObhodusArtwork.kt";s=p.read_text()
replace("import androidx.compose.foundation.Canvas\n","import androidx.compose.foundation.Canvas\nimport androidx.compose.foundation.layout.Box\n")
replace("    autoMotion: Boolean = false\n) {","    autoMotion: Boolean = false,\n    staticContent: (@Composable () -> Unit)? = null\n) {")
replace("    Canvas(modifier) {","    if(staticContent!=null && kind==ObhodusMotionKind.Static &&\n        (phase==ObhodusPhase.Connected || phase==ObhodusPhase.Disconnected)) {\n        Box(modifier){staticContent()}\n        return\n    }\n    Canvas(modifier) {")
p.write_text(s)
asset=Path(sys.argv[1])/"sharedUI/src/commonMain/composeResources/drawable/obhodus_photo_home_368.jpg"
asset.write_bytes((Path(__file__).parent/"obhodus_photo_home_368.jpg").read_bytes())
print("AWG_RC_368_PHOTO_HOME_NATIVE_CONTROLS_AND_ORIGINAL_MOTION_APPLIED")
