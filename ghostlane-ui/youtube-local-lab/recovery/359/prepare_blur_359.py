#!/usr/bin/env python3
"""Restore a stronger, bounded cached blur for owner-approved settings motion.
No additional timers, no per-frame allocations, and no effect when closed."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src'
p=root/'androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
a='''    // Opacity only: read the live fraction in draw, not composition.
    // The sheet keeps its own spring/gesture motion; no blur or offscreen layer.
    val settingsBackdropTint = MaterialTheme.colorScheme.background'''
b='''    // Owner prefers a more visible blur. Cache nine effects once per density
    // and only initialize/access them while settings are visible. No per-frame
    // RenderEffect construction or backdrop effect while the panel is closed.
    val blurDensity359 = androidx.compose.ui.platform.LocalDensity.current
    val blurCache359 = remember(blurDensity359) { lazy {
        List<RenderEffect?>(SettingsBackdropMotion348.MAX_STEP + 1) { step ->
            if (step == 0) null else {
                val radius = with(blurDensity359) { SettingsBackdropBlur359.radiusDp(step).dp.toPx() }
                BlurEffect(radius, radius)
            }
        }
    } }
    val blurStep359 = remember { derivedStateOf { SettingsBackdropMotion348.step(settingsFraction.floatValue) } }
    val settingsBackdropTint = MaterialTheme.colorScheme.background'''
once(a,b)
a='''            .then(if (isAppSettingsOpen) Modifier.drawWithContent {
                drawContent()
                val opacity=SettingsBackdropFade358.opacity(settingsFraction.floatValue)
                if(opacity>0f)drawRect(settingsBackdropTint.copy(alpha=opacity))
            }.clearAndSetSemantics {} else Modifier)'''
b='''            .then(if (isAppSettingsOpen) {
                val backdrop = if (android.os.Build.VERSION.SDK_INT >= 31) {
                    val effects = blurCache359.value
                    Modifier.graphicsLayer {
                        renderEffect = effects[blurStep359.value]
                        clip = true
                    }
                } else Modifier.drawWithContent {
                    drawContent()
                    val opacity = SettingsBackdropFade358.opacity(settingsFraction.floatValue)
                    if (opacity > 0f) drawRect(settingsBackdropTint.copy(alpha = opacity))
                }
                backdrop.clearAndSetSemantics {}
            } else Modifier)'''
once(a,b)
for i in ('androidx.compose.runtime.derivedStateOf','androidx.compose.ui.graphics.BlurEffect','androidx.compose.ui.graphics.RenderEffect'):
 assert i not in s
 once('import androidx.compose.runtime.Composable\n','import androidx.compose.runtime.Composable\nimport '+i+'\n')
assert s.count('BlurEffect(radius, radius)')==1
p.write_text(s)
common=root/'commonMain/kotlin/org/olcbox/app/ui/activities/SettingsBackdropBlur359.kt'
test=root/'commonTest/kotlin/org/olcbox/app/ui/activities/SettingsBackdropBlur359Test.kt'
assert not common.exists() and not test.exists()
common.write_text('''package org.olcbox.app.ui.activities

internal object SettingsBackdropBlur359 {
    const val STEP_DP = 1f
    fun radiusDp(step: Int): Float =
        step.coerceIn(0, SettingsBackdropMotion348.MAX_STEP) * STEP_DP
}
''')
test.write_text('''package org.olcbox.app.ui.activities

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SettingsBackdropBlur359Test {
    @Test fun boundedRadiusAndClosedBackdrop() {
        assertEquals(0f, SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(1f)))
        assertEquals(8f, SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(0f)))
        assertEquals(0f, SettingsBackdropBlur359.radiusDp(-1))
        assertEquals(8f, SettingsBackdropBlur359.radiusDp(100))
        val ramp = (1000 downTo 0).map { SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(it / 1000f)) }
        assertTrue(ramp.zipWithNext().all { (a,b) -> b >= a && b-a <= 1f })
    }
}
''')
print('OBHODUS_359_BOUNDED_BLUR_SOURCE_PASS')
