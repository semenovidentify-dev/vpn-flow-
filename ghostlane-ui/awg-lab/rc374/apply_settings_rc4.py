#!/usr/bin/env python3
"""RC4: separate stationary backdrop from translating transparent menu content."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new):
    assert s.count(old)==1,(old[:90],s.count(old))
    return s.replace(old,new)
p=a/'AndroidMainScreen.kt';sheet=a/'AndroidAppSettingsSheets.kt';home=c/'HomeScreenContent.kt'
before={str(x.relative_to(root)):sha(x) for x in (p,sheet,home)}
s=p.read_text()
old='''    Box(
        Modifier.fillMaxSize().graphicsLayer {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsFeather372(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            alpha=motion.homeAlpha
            clip=true
            renderEffect=if(motion.homeBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.homeBlurPx,motion.homeBlurPx) else null
        }
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)
    ) {'''
new='''    Box(
        Modifier.fillMaxSize()
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)
    ) {'''
s=swap(s,old,new)
s=swap(s,'    val settingsReducedMotion372 = (scope.coroutineContext[MotionDurationScale]?.scaleFactor ?: 1f) == 0f',
'''    val settingsReducedMotion372 = (scope.coroutineContext[MotionDurationScale]?.scaleFactor ?: 1f) == 0f
    val settingsDensity374=androidx.compose.ui.platform.LocalDensity.current.density''')
s=swap(s,'        LocalFlowHomeVisible provides !isAppSettingsOpen,',
'''        LocalFlowHomeVisible provides !isAppSettingsOpen,
        org.olcbox.app.ui.features.home.LocalSettingsHomeAppearance374 provides {
            org.olcbox.app.ui.features.home.settingsBackdrop374(settingsFraction.floatValue,settingsMoving,
                0f,settingsDensity374,android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
        },''')
s=swap(s,'import androidx.compose.ui.draw.drawWithContent','import androidx.compose.ui.draw.drawBehind\nimport androidx.compose.ui.graphics.luminance')
for line in ['import androidx.compose.ui.graphics.BlendMode\n','import androidx.compose.ui.graphics.Brush\n','import androidx.compose.ui.graphics.Color\n','import androidx.compose.ui.graphics.CompositingStrategy\n','import androidx.compose.ui.geometry.Size\n']:
    assert s.count(line)==1;s=s.replace(line,'')
old='''        Box(Modifier.fillMaxSize().graphicsLayer {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsContent373(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            translationX=motion.translationPx
            alpha=motion.sheetAlpha
            clip=true
            // AppSettingsSheet (header, icons, rows and panels) is the single
            // incoming layer. Keep its edge mask within that same moving layer.
            compositingStrategy=if(motion.featherPx>0.1f) CompositingStrategy.Offscreen else CompositingStrategy.Auto
            renderEffect=if(motion.contentBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.contentBlurPx,motion.contentBlurPx,
                    androidx.compose.ui.graphics.TileMode.Clamp) else null
        }.drawWithContent {
            drawContent()
            val m=org.olcbox.app.ui.features.home.settingsFeather372(
                settingsFraction.floatValue,settingsMoving,size.width,1.dp.toPx(),false,settingsReducedMotion372)
            // DstIn softens only the moving leading edge; content blur is applied once above.
            if(m.featherPx>0.1f) drawRect(
                brush=Brush.horizontalGradient(listOf(Color.Transparent,Color.White),startX=0f,endX=m.featherPx),
                size=Size(m.featherPx,size.height),blendMode=BlendMode.DstIn)
        }) {'''
new='''        // The entire material background stays fixed to the viewport. It is
        // never part of the translating or blurred settings content.
        val settingsWash374=settingsSheetWash374(MaterialTheme.colorScheme.background.luminance()<.5f)
        Box(Modifier.fillMaxSize().drawBehind {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsBackdrop374(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            if(motion.backdropAlpha>0f) drawRect(brush=settingsWash374,alpha=motion.backdropAlpha)
        })
        Box(Modifier.fillMaxSize().graphicsLayer {
            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsBackdrop374(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            translationX=motion.contentTranslationPx
            alpha=motion.contentAlpha
            // Only transparent settings content moves. No rectangular colored
            // layer, edge mask, or overlapping home controls.
            renderEffect=if(motion.contentBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.contentBlurPx,motion.contentBlurPx,
                    androidx.compose.ui.graphics.TileMode.Decal) else null
        }) {'''
s=swap(s,old,new)
p.write_text(s)
s=sheet.read_text()
s=swap(s,'    val base=if(dark)Color(0xFF18232D) else Color(0xFFF8FAFB)','    val base=settingsSheetBase374(dark)')
s=swap(s,'''    val wash=androidx.compose.ui.graphics.Brush.verticalGradient(
        if(dark)listOf(Color(0xFF263747),base,Color(0xFF202C37))
        else listOf(base,base))
    Box(Modifier.fillMaxSize().background(wash)) {''','''    // The parent owns the stationary full-viewport material background.
    Box(Modifier.fillMaxSize()) {''')
anchor='@OptIn(ExperimentalMaterial3Api::class)\n@Composable\ninternal fun AppSettingsSheet('
helper='''internal fun settingsSheetBase374(dark:Boolean)=if(dark)Color(0xFF18232D) else Color(0xFFF8FAFB)
internal fun settingsSheetWash374(dark:Boolean):androidx.compose.ui.graphics.Brush {
    val base=settingsSheetBase374(dark)
    return androidx.compose.ui.graphics.Brush.verticalGradient(
        if(dark)listOf(Color(0xFF263747),base,Color(0xFF202C37)) else listOf(base,base))
}

'''
s=swap(s,anchor,helper+anchor)
sheet.write_text(s)
s=home.read_text()
anchor='''    val fullPortalBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    Box(modifier.fillMaxSize()) {
    if(portal37!=null) FullPortalArtwork37(portal37,Modifier.matchParentSize().capturePortalBounds37(fullPortalBounds37))
    Scaffold(
        modifier = Modifier.fillMaxSize(),'''
new='''    val fullPortalBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val settingsAppearance374=LocalSettingsHomeAppearance374.current
    Box(modifier.fillMaxSize()) {
    if(portal37!=null) FullPortalArtwork37(portal37,Modifier.matchParentSize().capturePortalBounds37(fullPortalBounds37)
        .graphicsLayer {
            val motion=settingsAppearance374()
            renderEffect=if(motion.artBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.artBlurPx,motion.artBlurPx,
                    androidx.compose.ui.graphics.TileMode.Clamp) else null
        })
    Scaffold(
        modifier = Modifier.fillMaxSize().graphicsLayer {
            alpha=settingsAppearance374().homeControlsAlpha
        },'''
s=swap(s,anchor,new)
# The default context does nothing outside the Android settings root.
a0='/**\n * The home screen with no view models in it.'
s=swap(s,a0,'''internal val LocalSettingsHomeAppearance374=compositionLocalOf<()->SettingsBackdrop374>{
    { settingsBackdrop374(1f,false,0f,1f,false,false) }
}

'''+a0)
home.write_text(s)
added=c/'SettingsBackdrop374.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,sheet,home,added)}
receipt={'base':'8479073a5539607297e225fbbe48464f5d1f68e4','before':before,'after':after,'version':'37.0.0-rc.4','versionCode':101004}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC4_STATIONARY_BACKDROP_EXACT_ANCHORS_APPLIED')
