package org.olcbox.app.ui.features.home

internal const val PortalArtworkHeightPerWidth371 = 1275f/841f
internal fun portalPalette371(frame:PortalFrame371):Pair<Long,Long> = when(frame){
    PortalFrame371.Off->Pair(0xFF96AFCC,0xFF4E643D)
    PortalFrame371.First->Pair(0xFF8EA1B6,0xFF304814)
    PortalFrame371.Second->Pair(0xFF9EC5EA,0xFF536B21)
    PortalFrame371.Hold->Pair(0xFF7BACD7,0xFF4D6C1B)
    PortalFrame371.On->Pair(0xFF60ABE5,0xFF51661E)
}
