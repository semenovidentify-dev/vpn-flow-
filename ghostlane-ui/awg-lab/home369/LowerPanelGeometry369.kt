package org.olcbox.app.ui.features.home

/** The panel and optional notices are measured before the art. No guessed font reserve. */
internal data class LowerPanelGeometry369(val artHeight:Int,val panelY:Int,val footerY:Int,val totalHeight:Int)
internal fun lowerPanelGeometry369(viewport:Int,idealArt:Int,panel:Int,footer:Int,overlap:Int):LowerPanelGeometry369 {
    require(viewport>=0&&idealArt>0&&panel>=0&&footer>=0&&overlap>=0)
    // On genuinely compact/large-font screens give the measured whole glass
    // plate (including its bottom padding) priority over a fixed artwork size.
    // Normal/tall art still uses all available height; extreme overflow scrolls.
    val minimumArt=(idealArt*.76f).toInt().coerceAtLeast(1)
    val shared=overlap.coerceAtMost(minimumArt)
    val art=maxOf(minimumArt,viewport-panel-footer+shared)
    val panelY=art-shared
    val footerY=panelY+panel
    return LowerPanelGeometry369(art,panelY,footerY,footerY+footer)
}
