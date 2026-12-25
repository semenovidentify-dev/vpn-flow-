#!/usr/bin/env python3
"""Honor the owner's opacity-only settings transition; no GPU blur layer.
Preserve existing sheet translation, gesture targets, haptics and navigation.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
a="""    // Nine immutable, cached effects. No per-frame RenderEffect construction.
    // The dashboard layer observes only the quantized step; sheet translation
    // remains smooth and independent, observing its original progress each frame.
    val blurDensity = androidx.compose.ui.platform.LocalDensity.current
    val blurSteps = remember(blurDensity) {
        List<RenderEffect?>(SettingsBackdropMotion348.MAX_STEP + 1) { step ->
            if (step == 0) null else {
                val radius = with(blurDensity) { (step * SettingsBackdropMotion348.STEP_DP).dp.toPx() }
                BlurEffect(radius, radius)
            }
        }
    }
    val blurStep348 = remember { derivedStateOf {
        SettingsBackdropMotion348.step(settingsFraction.floatValue)
    } }
"""
b="""    // Opacity only: read the live fraction in draw, not composition.
    // The sheet keeps its own spring/gesture motion; no blur or offscreen layer.
    val settingsBackdropTint = MaterialTheme.colorScheme.background
"""
assert s.count(a)==1
s=s.replace(a,b,1)
a="""            .then(if (isAppSettingsOpen) Modifier.graphicsLayer {
                renderEffect = blurSteps[blurStep348.value]
                clip = true
            }.clearAndSetSemantics {} else Modifier)"""
b="""            .then(if (isAppSettingsOpen) Modifier.drawWithContent {
                drawContent()
                val opacity=SettingsBackdropFade358.opacity(settingsFraction.floatValue)
                if(opacity>0f)drawRect(settingsBackdropTint.copy(alpha=opacity))
            }.clearAndSetSemantics {} else Modifier)"""
assert s.count(a)==1
s=s.replace(a,b,1)
for line in ('import androidx.compose.runtime.derivedStateOf\n','import androidx.compose.ui.graphics.BlurEffect\n','import androidx.compose.ui.graphics.RenderEffect\n'):
    assert s.count(line)==1
    s=s.replace(line,'',1)
a='import androidx.compose.ui.Modifier\n'
assert s.count(a)==1
s=s.replace(a,a+'import androidx.compose.ui.draw.drawWithContent\n',1)
assert all(x not in s for x in ('BlurEffect','RenderEffect','blurSteps','renderEffect ='))
# The initial settings read can wait for disk; do it on IO. Later
# toggle operations already save preferences on IO before syncing.
a='        LaunchedEffect(Unit){YoutubeExperimentControl353.syncPreference(context)}'
assert s.count(a)==1
s=s.replace(a,'        LaunchedEffect(Unit){kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO){YoutubeExperimentControl353.syncPreference(context)}}',1)
p.write_text(s)
smart=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/SmartConnectionService334.kt'
sm=smart.read_text()
a='                show(if (startAccepted) "Подключение по мобильной сети" else "Нажмите для подключения")'
assert sm.count(a)==1
sm=sm.replace(a,'                show(if (startAccepted) { if(experimentalWifi) "Подключение YouTube по Wi-Fi" else "Подключение по мобильной сети" } else "Нажмите для подключения")',1)
smart.write_text(sm)
common=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/SettingsBackdropFade358.kt'
test=root/'sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/activities/SettingsBackdropFade358Test.kt'
assert not common.exists() and not test.exists()
common.write_text("""package org.olcbox.app.ui.activities

internal object SettingsBackdropFade358 {
    const val MAX_OPACITY=0.22f
    fun opacity(hiddenFraction:Float):Float {
        if(!hiddenFraction.isFinite())return 0f
        val progress=1f-hiddenFraction.coerceIn(0f,1f)
        return MAX_OPACITY*progress*progress*(3f-2f*progress)
    }
}
""")
test.write_text("""package org.olcbox.app.ui.activities

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SettingsBackdropFade358Test {
    @Test fun endpointsAndInvalidValues(){
        assertEquals(0f,SettingsBackdropFade358.opacity(1f))
        assertEquals(SettingsBackdropFade358.MAX_OPACITY,SettingsBackdropFade358.opacity(0f),0.0001f)
        assertEquals(0f,SettingsBackdropFade358.opacity(Float.NaN))
        assertEquals(0f,SettingsBackdropFade358.opacity(2f))
        assertEquals(SettingsBackdropFade358.MAX_OPACITY,SettingsBackdropFade358.opacity(-1f),0.0001f)
    }
    @Test fun fadeMonotonicAndBounded(){
        val fades=(1000 downTo 0).map{SettingsBackdropFade358.opacity(it/1000f)}
        assertTrue(fades.zipWithNext().all{(a,b)->b>=a})
        assertTrue(fades.all{it>=0f && it<=SettingsBackdropFade358.MAX_OPACITY+0.000001f})
    }
}
""")
print('OBHODUS_358_OPACITY_ONLY_SETTINGS_SOURCE_PASS')
