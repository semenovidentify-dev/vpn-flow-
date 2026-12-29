#!/usr/bin/env python3
"""Overlay over exact restored RC1; fail closed if an anchor is missing."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1])
here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
def sub(path,old,new,expected=1):
    s=path.read_text()
    n=s.count(old)
    if n!=expected: raise SystemExit(f'{path.name}: expected {expected} anchors, got {n}: {old[:90]}')
    path.write_text(s.replace(old,new))
main=a/'AndroidMainScreen.kt'
sub(main,'import androidx.compose.ui.graphics.graphicsLayer','''import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.MotionDurationScale''')
sub(main,'    val scope = rememberCoroutineScope()','''    val scope = rememberCoroutineScope()
    val settingsReducedMotion372 = (scope.coroutineContext[MotionDurationScale]?.scaleFactor ?: 1f) == 0f''',expected=2)
# A separate secondary composable also has a rememberCoroutineScope; remove its unused variable.
s=main.read_text();i=s.rfind('    val settingsReducedMotion372 = (scope.coroutineContext[MotionDurationScale]?.scaleFactor ?: 1f) == 0f')
s=s[:i]+s[i:].replace('    val settingsReducedMotion372 = (scope.coroutineContext[MotionDurationScale]?.scaleFactor ?: 1f) == 0f\n','',1);main.write_text(s)
sub(main,'org.olcbox.app.ui.features.home.settingsMotion371(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31)',
    'org.olcbox.app.ui.features.home.settingsFeather372(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)',expected=2)
sub(main,'''            translationX=motion.translationPx
            alpha=1f
            clip=true
            // Never blur the incoming text or reveal ghosted home through it.
            renderEffect=null
        }) {''','''            translationX=motion.translationPx
            alpha=motion.sheetAlpha
            clip=true
            // Only a moving layer is composited for the leading-edge alpha mask.
            compositingStrategy=if(motion.featherPx>0.1f) CompositingStrategy.Offscreen else CompositingStrategy.Auto
            renderEffect=null
        }.drawWithContent {
            drawContent()
            val m=org.olcbox.app.ui.features.home.settingsFeather372(
                settingsFraction.floatValue,settingsMoving,size.width,1.dp.toPx(),false,settingsReducedMotion372)
            // DstIn is confined to the leading 22dp strip; neither text nor whole resting sheet is blurred.
            if(m.featherPx>0.1f) drawRect(
                brush=Brush.horizontalGradient(listOf(Color.Transparent,Color.White),startX=0f,endX=m.featherPx),
                size=Size(m.featherPx,size.height),blendMode=BlendMode.DstIn)
        }) {''')
sheets=a/'AndroidAppSettingsSheets.kt'
sub(sheets,'val base=if(dark)Color(0xFF18232D) else Color(0xFFF0F4F7)','val base=if(dark)Color(0xFF18232D) else Color(0xFFF8FAFB)')
sub(sheets,'else listOf(Color(0xFFE5EDF5),Color(0xFFF5F7FA),Color(0xFFE9EFF4)))','else listOf(base,base))')
versions=a/'VersionDisplay372.kt'
sub(versions,'    val panelLabel:String get()="$appLabel · $awgLabel"','''    val panelLabel:String get() {
        val major=appVersionName?.let { Regex("^v?([0-9]+)\\\\.[0-9]+\\\\.[0-9]+-rc(?:\\\\.[0-9]+)?$").matchEntire(it)?.groupValues?.get(1) }
        val release=major?.let{"Релиз-кандидат $it"} ?: appVersionText
        return "$release\\nAmneziaWG ${awgGoTag?.removePrefix("v") ?: "версия неизвестна"}"
    }''')
shutil.copyfile(here/'SettingsFeather372.kt',c/'SettingsFeather372.kt')
print('RC2_SETTINGS_OVERLAY_APPLIED')
