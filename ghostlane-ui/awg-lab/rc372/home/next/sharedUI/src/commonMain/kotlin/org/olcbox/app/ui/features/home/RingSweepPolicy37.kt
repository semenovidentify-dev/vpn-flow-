package org.olcbox.app.ui.features.home

/** Decorative vignette only. Never expose sweep angle as VPN progress. */
internal enum class RingPhase37 { Idle, Connecting, Reconnecting, Connected, Stopping, Failed }
internal enum class RingMode37 { Off, Pending, On }
internal const val RingPartialDegrees37=270f
internal const val RingSweepMillis37=3600
internal const val RingConfirmedFinishMillis37=360
internal const val RingPulseMinAlpha37=.93f
internal const val RingPulseHalfMillis37=1450

internal fun ringMode37(phase:RingPhase37,blocked:Boolean,globallyConfirmed:Boolean):RingMode37=when {
    blocked -> RingMode37.Off
    phase==RingPhase37.Connected && globallyConfirmed -> RingMode37.On
    phase==RingPhase37.Connecting || phase==RingPhase37.Reconnecting -> RingMode37.Pending
    else -> RingMode37.Off
}
internal data class RingObservation37(val mode:RingMode37=RingMode37.Off,val angle:Float=0f)
internal fun ringObserve37(old:RingObservation37,mode:RingMode37,reducedMotion:Boolean,visible:Boolean=true):RingObservation37=when(mode) {
    RingMode37.Off -> RingObservation37(mode,0f)
    // Only after proof: finish the remaining arc quickly and smoothly while
    // visible. Already-connected entry/reduced motion/hidden state are static ON.
    RingMode37.On -> RingObservation37(mode,when {
        !visible || reducedMotion || old.mode==RingMode37.Off -> 360f
        old.mode==RingMode37.Pending -> old.angle.coerceIn(0f,RingPartialDegrees37)
        else -> old.angle.coerceIn(0f,360f)
    })
    RingMode37.Pending -> RingObservation37(mode,when {
        reducedMotion -> RingPartialDegrees37
        old.mode==RingMode37.Pending -> old.angle.coerceIn(0f,RingPartialDegrees37)
        else -> 0f
    })
}
internal fun ringDrawAngle37(actualMode:RingMode37,visual:RingObservation37,reducedMotion:Boolean=false):Float=when(actualMode) {
    RingMode37.Off -> 0f
    RingMode37.On -> if(reducedMotion)360f else when(visual.mode) {
        RingMode37.Pending -> visual.angle.coerceIn(0f,RingPartialDegrees37)
        RingMode37.On -> visual.angle.coerceIn(0f,360f)
        RingMode37.Off -> 360f
    }
    RingMode37.Pending -> if(reducedMotion)RingPartialDegrees37 else if(visual.mode!=RingMode37.Pending)0f
        else visual.angle.coerceIn(0f,RingPartialDegrees37)
}
internal fun ringMayAnimate37(mode:RingMode37,visible:Boolean,reducedMotion:Boolean)=
    mode==RingMode37.Pending && visible && !reducedMotion

internal fun ringMayFinish37(mode:RingMode37,visible:Boolean,reducedMotion:Boolean,angle:Float)=
    mode==RingMode37.On && visible && !reducedMotion && angle<360f
