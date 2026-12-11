package org.olcbox.app.log

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class BetaDiagnosticSnapshotTest {
    @Test fun exactBuildAndBattery() {
        val lines = BetaDiagnosticSnapshot.lines("35.6.319", 100681, "Pixel 10", 37, 321, 50, 100, 0)
        assertEquals(listOf("App version: 35.6.319", "App build: 100681", "Device: Pixel 10; API: 37",
            "Battery temperature (snapshot): 32.1 C", "Battery level (snapshot): 50%", "Power source: unplugged"), lines)
    }

    @Test fun missingValuesNotZero() {
        val lines = BetaDiagnosticSnapshot.lines(null, null, null, 0, null, null, null, null)
        assertTrue(lines.all { "unavailable" in it })
    }

    @Test fun rejectsInjectedMetadata() {
        val secret = "test-secret\nroom=private"
        val lines = BetaDiagnosticSnapshot.lines(secret, -1, secret, 1000, Int.MIN_VALUE, -1, 0, -1)
        assertFalse(lines.joinToString().contains(secret))
        assertTrue(lines.all { "unavailable" in it })
    }

    @Test fun negativeTemperatureAndLargeScale() {
        val lines = BetaDiagnosticSnapshot.lines("35.6.319", 1, "Pixel 9", 36, -5, Int.MAX_VALUE, Int.MAX_VALUE, 2)
        assertTrue("Battery temperature (snapshot): -0.5 C" in lines)
        assertTrue("Battery level (snapshot): 100%" in lines)
        assertTrue("Power source: plugged" in lines)
    }
    @Test fun metadataSurvivesScrubbedExport() {
        val metadata = BetaDiagnosticSnapshot.lines("35.6.319", 100681, "Pixel 10", 37, 321, 50, 100, 0)
        val output = LogsExport.build(emptyList(), metadata + listOf(
            "core: olcrtc://crypt1/dummy_beta_secret",
            "core: dial 203.0.113.77:443 failed"
        ), CorePin.COMMIT)
        for (line in metadata) assertTrue(output.lines().contains(line), output)
        assertFalse(output.contains("dummy_beta_secret"), output)
        assertFalse(output.contains("203.0.113.77"), output)
        assertTrue(output.contains("--- tunnel diagnostics ---"), output)
    }
}
