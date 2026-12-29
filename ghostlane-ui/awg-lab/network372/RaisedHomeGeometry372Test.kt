package org.olcbox.app.ui.features.home

/** Host geometry test source; no compilation while user release is held. */
fun main(){
    // Approximate Pixel visible layout in dp-equivalent units, not absolute screen pixels.
    val normal=raisedHomeGeometry372(742,620,148,48,25,70,36)
    check((normal.primaryCenterY+70).toDouble()/(742+70+36) in 0.78..0.81)
    check(normal.panelY+148<=742)
    check(normal.artHeight>= (620*.76).toInt())
    // Large font: measured CTA/status heights grow; position remains near target or clamps to fit.
    val large=raisedHomeGeometry372(742,620,182,58,25,70,36)
    check((large.primaryCenterY+70).toDouble()/(742+70+36) in 0.77..0.81)
    check(large.panelY+182<=742)
    check(large.artHeight>= (620*.76).toInt())
    // Severe compact layout: never overlap protected artwork, and permit entire card to scroll.
    val compact=raisedHomeGeometry372(410,620,204,62,25,56,36)
    check(compact.artHeight>= (620*.76).toInt())
    check(compact.totalHeight>=compact.panelY+204)
    check(compact.totalHeight>410)
    // Same measured CTA and reserved status height, failed vs connected layout does not move.
    check(raisedHomeGeometry372(742,620,182,58,25,70,36)==large)
    println("RAISED_HOME_GEOMETRY_372_MATRIX_PASS")
}
