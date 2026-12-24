package org.olcbox.app.ui.activities

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SettingsBackdropMotion348Test {
    @Test fun clearAtClosedAndSameFourDpEndpoint() {
        assertEquals(0, SettingsBackdropMotion348.step(1f))
        assertEquals(8, SettingsBackdropMotion348.step(0f))
        assertEquals(4f, SettingsBackdropMotion348.MAX_STEP * SettingsBackdropMotion348.STEP_DP)
    }

    @Test fun smoothQuantizedRampIsMonotonicAndBounded() {
        val steps = (1000 downTo 0).map { SettingsBackdropMotion348.step(it / 1000f) }
        assertTrue(steps.zipWithNext().all { (a,b) -> b >= a && b-a <= 1 })
        assertEquals((0..8).toSet(), steps.toSet())
        assertEquals(1, SettingsBackdropMotion348.step(.8f))
        assertEquals(4, SettingsBackdropMotion348.step(.5f))
        assertEquals(8, SettingsBackdropMotion348.step(.1f))
    }

    @Test fun malformedOrOvershootProgressIsSafe() {
        assertEquals(0, SettingsBackdropMotion348.step(Float.NaN))
        assertEquals(0, SettingsBackdropMotion348.step(2f))
        assertEquals(8, SettingsBackdropMotion348.step(-1f))
    }
}
