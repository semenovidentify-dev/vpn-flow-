package org.olcbox.app.ui.activities

import kotlin.math.abs

internal data class SettingsGestureSnapshot377(
    val homeScreen:Boolean,val sheetOpen:Boolean,val moving:Boolean,
    val rootAllowsSwipe:Boolean,val settleRetarget:Boolean
){
    val canOpen:Boolean get()=homeScreen && if(moving)settleRetarget else !sheetOpen
    val canClose:Boolean get()=homeScreen && if(moving)settleRetarget else sheetOpen&&rootAllowsSwipe
}
internal enum class SettingsGestureIntent377 { Wait, Reject, Open, Close }
internal data class SettingsPullStart377(val hidden:Float,val fallbackOpen:Boolean,val anchorPx:Float)

/** Symmetric direction hysteresis. A small off-axis tremor is not a permanent
 * rejection; a definite vertical drag or wrong-direction drag still belongs
 * to its child/native system. Root consumes horizontal qualification at Initial. */
internal fun settingsIntent377(dx:Float,dy:Float,slop:Float,canOpen:Boolean,canClose:Boolean):SettingsGestureIntent377 {
    val threshold=slop.coerceAtLeast(.1f)
    val ax=abs(dx);val ay=abs(dy)
    if(ay>=threshold && ay>=ax*1.15f)return SettingsGestureIntent377.Reject
    if(ax<threshold || ax<ay*1.15f)return SettingsGestureIntent377.Wait
    return if(dx<0f && canOpen)SettingsGestureIntent377.Open
        else if(dx>0f && canClose)SettingsGestureIntent377.Close else SettingsGestureIntent377.Reject
}

/** A child that clearly began vertical scrolling at Main keeps it on Final.
 * The CTA's own horizontal anti-tap guard must not veto an intended root drag. */
internal fun settingsChildVerticalClaim377(dx:Float,dy:Float,stepX:Float,stepY:Float,consumed:Boolean):Boolean =
    consumed && (abs(dy)>=abs(dx)||abs(stepY)>abs(stepX))

internal fun settingsDragProgress377(travelPx:Float,anchorPx:Float,viewportPx:Float):Float =
    ((travelPx-anchorPx)/viewportPx.coerceAtLeast(1f)).coerceIn(0f,1f)
internal fun settingsHidden377(startHidden:Float,opening:Boolean,progress:Float):Float =
    (startHidden+(if(opening)-progress else progress)).coerceIn(0f,1f)

/** 32dp deliberate slow pull, or a genuine short fast flick. A two-event
 * coalesced trace can have no reliable VelocityTracker result: use its net
 * displacement/time only for short monotonic traces, never for a reversal. */
internal fun settingsCommit377(progress:Float,travelDp:Float,peakDp:Float,velocityDp:Float,
                              elapsedMs:Long,samples:Int,cancelled:Boolean):Boolean {
    if(cancelled||travelDp<=0f)return false
    val retreat=(peakDp-travelDp).coerceAtLeast(0f)
    // Reject a meaningful deliberate reverse, not a single jittery UP sample.
    if(retreat>=7f&&velocityDp< -300f)return false
    if(retreat>=18f&&retreat>=peakDp*.55f&&travelDp<32f)return false
    val fallback=if((samples<=2||abs(velocityDp)<1f)&&elapsedMs in 1L..160L&&retreat<6f)
        travelDp*1000f/elapsedMs.toFloat() else velocityDp
    return progress>=.12f||travelDp>=32f||(travelDp>=16f&&fallback>=450f)
}
