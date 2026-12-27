package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertEquals

class YoutubeSafety368Test {
    @Test fun physicalNetworkMatrix() {
        for (mask in 0..127) {
            fun flag(n: Int) = (mask and (1 shl n)) != 0
            assertEquals(mask == 57, youtubeWifi368(flag(0),flag(1),flag(2),flag(3),
                flag(4),flag(5),flag(6)), "network mask=$mask")
        }
    }

    @Test fun noCrossProcessOrInvertedIntervals() {
        val a = ProcessSample368(15, 20, 10, 10)
        val b = ProcessSample368(15, 1020, 1410, 1010)
        assertEquals("cpu_window_ms=1000 cpu_used_ms=1400 cpu_permille=1400 device_awake_ms=1000",
            b.interval(a))
        for (p in listOf(a, b.copy(started=16), b.copy(cpu=9), b.copy(awake=8),
                         b.copy(elapsed=10), b.copy(cpu=Long.MAX_VALUE)))
            assertEquals("cpu_window=baseline", p.interval(a))
        assertEquals("cpu_window=baseline", a.interval(null))
    }
}
