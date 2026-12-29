package org.olcbox.app.ui.features.home

import kotlin.math.PI
import kotlin.math.sin

internal const val PortalHoldCycleMillis378=2400
internal const val PortalHighlightDegrees378=38f

internal fun smoothPortal378(t:Float):Float {
    val p=t.coerceIn(0f,1f)
    return p*p*(3f-2f*p)
}
internal fun portalPendingAngle378(start:Float,t:Float):Float =
    start.coerceIn(0f,RingPartialDegrees37)+(RingPartialDegrees37-start.coerceIn(0f,RingPartialDegrees37))*smoothPortal378(t)
internal fun portalPendingVelocity378(start:Float,millis:Int,t:Float):Float {
    val p=t.coerceIn(0f,1f)
    return (RingPartialDegrees37-start.coerceIn(0f,RingPartialDegrees37))*6f*p*(1f-p)*1000f/millis.coerceAtLeast(1)
}
internal fun portalFinishDuration378(start:Float):Int =
    (720f+180f*((360f-start.coerceIn(0f,360f))/360f)).toInt()

/** Bounded monotone Hermite finish. Continue the visible pending sweep's
 * last velocity, not a sudden fixed-speed catch-up, then come to rest at 360
 * only after real service proof. */
internal fun portalFinishAngle378(start:Float,initialVelocity:Float,millis:Int,t:Float):Float {
    val a=start.coerceIn(0f,360f)
    val d=360f-a
    if(d<=0f)return 360f
    val p=t.coerceIn(0f,1f)
    val slope=(initialVelocity.coerceAtLeast(0f)*millis/1000f/d).coerceIn(0f,3f)
    val blend=smoothPortal378(p)+slope*p*(1f-p)*(1f-p)
    return (a+d*blend).coerceIn(a,360f)
}
internal fun portalPhase378(value:Float):Float =
    if(value>=0f) value%1f else 0f

/** Draw-only decorative plan, never exposed as connection progress.
 * The pending highlight travels strictly inside the already-drawn 270° cap.
 * Confirmation crossfades exact ON artwork and gradually removes lime glow. */
internal data class PortalDraw378(
    val angle:Float,val warmMix:Float,val onMix:Float,val glowAlpha:Float,
    val highlightStart:Float,val highlightSweep:Float,val highlightAlpha:Float
)
internal fun portalDraw378(actual:RingMode37,visual:RingObservation37,finishProgress:Float,
                           activityPhase:Float,visible:Boolean):PortalDraw378 {
    if(actual==RingMode37.Off)return PortalDraw378(0f,0f,0f,0f,0f,0f,0f)
    val angle=ringDrawAngle37(actual,visual)
    val onMix=when {
        actual!=RingMode37.On -> 0f
        visual.mode==RingMode37.Off -> 1f // already-confirmed entry, no replay
        !visible -> 1f
        else -> smoothPortal378(finishProgress)
    }
    val warm=(angle/RingPartialDegrees37).coerceIn(0f,1f)
    val phase=portalPhase378(activityPhase)
    val active=visible && angle>=RingPartialDegrees37 && onMix<1f
    val envelope=if(active)sin(PI*phase).toFloat().let{it*it} else 0f
    val sweep=if(active)PortalHighlightDegrees378 else 0f
    val start=if(active)phase*(RingPartialDegrees37-sweep) else 0f
    return PortalDraw378(angle,warm,onMix,(1f-onMix)*(1f-.16f*envelope),
        start,sweep,.72f*envelope*(1f-onMix))
}
