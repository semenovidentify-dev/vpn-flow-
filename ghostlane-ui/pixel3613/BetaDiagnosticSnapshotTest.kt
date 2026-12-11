package org.olcbox.app.log

import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

object BetaDiagnosticSnapshotTest {
    fun exactBuildAndBattery() {
        val lines = BetaDiagnosticSnapshot.lines("35.6.319", 100681, "Pixel 10", 37, 321, 50, 100, 0)
        assertEquals(listOf("App version: 35.6.319", "App build: 100681", "Device: Pixel 10; API: 37",
            "Battery temperature (snapshot): 32.1 C", "Battery level (snapshot): 50%", "Power source: unplugged"), lines)
    }

    fun missingValuesNotZero() {
        val lines = BetaDiagnosticSnapshot.lines(null, null, null, 0, null, null, null, null)
        assertTrue(lines.all { "unavailable" in it })
    }

    fun rejectsInjectedMetadata() {
        val secret = "test-secret\nroom=private"
        val lines = BetaDiagnosticSnapshot.lines(secret, -1, secret, 1000, Int.MIN_VALUE, -1, 0, -1)
        assertFalse(lines.joinToString().contains(secret))
        assertTrue(lines.all { "unavailable" in it })
    }

    fun negativeTemperatureAndLargeScale() {
        val lines = BetaDiagnosticSnapshot.lines("35.6.319", 1, "Pixel 9", 36, -5, Int.MAX_VALUE, Int.MAX_VALUE, 2)
        assertTrue("Battery temperature (snapshot): -0.5 C" in lines)
        assertTrue("Battery level (snapshot): 100%" in lines)
        assertTrue("Power source: plugged" in lines)
    }
}

fun main() {
    BetaDiagnosticSnapshotTest.exactBuildAndBattery()
    BetaDiagnosticSnapshotTest.missingValuesNotZero()
    BetaDiagnosticSnapshotTest.rejectsInjectedMetadata()
    BetaDiagnosticSnapshotTest.negativeTemperatureAndLargeScale()
    println("4 host cases PASS")
}
