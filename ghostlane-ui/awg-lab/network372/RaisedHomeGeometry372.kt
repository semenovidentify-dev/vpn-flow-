package org.olcbox.app.ui.features.home

import kotlin.math.roundToInt

internal data class RaisedHomeGeometry372(val artHeight:Int,val panelY:Int,val totalHeight:Int,val primaryCenterY:Int)
/** Primary alignment is measured, not a guessed button height. Preserve minimum fit
 * of artwork; when card and artwork cannot fit, use the existing scrolling surface. */
internal fun raisedHomeGeometry372(viewport:Int,idealArt:Int,panel:Int,primaryCenter:Int,
                                  overlap:Int,top:Int,bottom:Int):RaisedHomeGeometry372 {
    require(viewport>=0&&idealArt>0&&panel>=0&&primaryCenter in 0..panel&&overlap>=0&&top>=0&&bottom>=0)
    val minimumArt=(idealArt*.76f).toInt().coerceAtLeast(1)
    val shared=overlap.coerceAtMost(minimumArt)
    val earliest=minimumArt-shared
    // Target ~79% of visible screen height, not a hardcoded Pixel coordinate.
    val desiredCenter=((viewport+top+bottom)*.79f).roundToInt()-top
    val latestFit=(viewport-panel).coerceAtLeast(earliest)
    val y=(desiredCenter-primaryCenter).coerceIn(earliest,latestFit)
    val art=y+shared
    return RaisedHomeGeometry372(art,y,maxOf(viewport,y+panel),y+primaryCenter)
}
