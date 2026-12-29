package org.olcbox.app.ui.features.home

/** A vignette, not a percent-complete estimate. ON requires the same globally
 * confirmed phase that owns the primary, status and timer. */
internal enum class PortalFrame371 { Off, First, Second, Hold, On }
internal const val PortalBeatMillis371 = 760L
internal fun portalPending371(phase:ObhodusPhase, blocked:Boolean):Boolean=
    !blocked && (phase==ObhodusPhase.Connecting || phase==ObhodusPhase.Reconnecting)
internal fun portalFrame371(phase:ObhodusPhase,blocked:Boolean,beat:Int):PortalFrame371=when {
    blocked -> PortalFrame371.Off
    phase==ObhodusPhase.Connected -> PortalFrame371.On
    portalPending371(phase,blocked)->when {
        beat<0 -> PortalFrame371.Off
        beat==0 -> PortalFrame371.First
        beat==1 -> PortalFrame371.Second
        else -> PortalFrame371.Hold
    }
    else -> PortalFrame371.Off
}

/** Absolute displacement is intentional: final UP may be the only large delta. */
internal fun primaryDragReject371(dx:Float,dy:Float,slop:Float,pointers:Int):Boolean=
    pointers!=1 || dx*dx+dy*dy>=slop*slop
