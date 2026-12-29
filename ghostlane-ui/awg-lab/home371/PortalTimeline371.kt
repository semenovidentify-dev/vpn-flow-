package org.olcbox.app.ui.features.home

/** A vignette, not a percent-complete estimate. ON requires the same globally
 * confirmed phase that owns the primary, status and timer. */
internal enum class PortalFrame371 { Off, First, Second, Hold, On }
internal const val PortalBeatMillis371 = 1000L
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


internal data class PortalObservation371(val phase:ObhodusPhase?=null,val blocked:Boolean=false,val beat:Int=-1)
/** A session survives removal of Home while settings cover it. New actual
 * pending phase starts the vignette; hidden pending Home holds without timers. */
internal fun portalObservation371(previous:PortalObservation371,phase:ObhodusPhase,blocked:Boolean,visible:Boolean):PortalObservation371 {
    val beat=when {
        !portalPending371(phase,blocked)->-1
        !visible->2
        previous.phase==phase&&previous.blocked==blocked->previous.beat
        else->-1
    }
    return PortalObservation371(phase,blocked,beat)
}

/** One shared fraction controls reversible full-width sheet motion. The opaque
 * incoming sheet never receives blur. Only exposed Home dims/softens. */
internal data class SettingsMotion371(val translationPx:Float,val homeAlpha:Float,val homeBlurPx:Float)
internal fun settingsMotion371(hidden:Float,moving:Boolean,widthPx:Float,dpPx:Float,blurCapable:Boolean):SettingsMotion371 {
    val h=hidden.coerceIn(0f,1f)
    val revealed=if(moving)1f-h else 0f
    return SettingsMotion371(widthPx*h,1f-.22f*revealed,if(blurCapable)14f*dpPx*revealed else 0f)
}
