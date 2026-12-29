package org.olcbox.app.ui.features.home

import org.olcbox.app.ui.activities.InstalledVersionDisplay372

fun main() {
    val display = InstalledVersionDisplay372("1.0.0", 101009L, "v3.1.20260814")
    check(display.panelLabel == "1.0.0\nAmneziaWG 3.1.20260814")
    check(InstalledVersionDisplay372("37.0.0-rc.8", 101008, null).panelLabel.startsWith("37 RC"))
    var cases = 0
    for (actual in RingMode37.entries) for (mode in RingMode37.entries) {
        for (i in 0..360 step 3) for (shown in listOf(true, false)) {
            val visual = RingObservation37(mode, i.toFloat())
            val base = portalDraw378(actual, visual, i / 360f, 0f, shown)
            for (phase in 1..16) {
                val glow = portalDraw378(actual, visual, i / 360f, phase / 16f, shown)
                check(base.warmMix == glow.warmMix && base.onMix == glow.onMix)
                cases++
            }
        }
    }
    println("RELEASE_LABEL_FROST_EQUIVALENCE_PASS $cases")
}
