package org.olcbox.app.ui.features.home

import kotlin.math.abs
import kotlin.math.hypot

internal enum class OrbAction111 { Start, Stop, Cancel, None }
internal enum class OrbTouch111 { VisibleOrb, HiddenZone, Water, Outside }
internal data class OrbPoint111(val x:Float,val y:Float)
internal const val OrbRadius111=59.6f
internal const val OrbSurface111=354.05f
internal const val OrbRestX111=216f
internal const val OrbRestY111=273.1f
internal const val OrbSinkY111=OrbSurface111+OrbRadius111+16f
internal fun orbLogical111(px:Float,py:Float,width:Float,height:Float):OrbPoint111 {
    val scale=maxOf(width/432f,height/970f).coerceAtLeast(.001f)
    return OrbPoint111((px-(width-432f*scale)/2f)/scale,(py-(height-970f*scale)/2f)/scale)
}
internal fun orbTouch111(p:OrbPoint111,action:OrbAction111,ball:OrbPoint111):OrbTouch111 {
    if(action==OrbAction111.Start && ball.y-OrbRadius111<OrbSurface111 && p.y<OrbSurface111 && hypot(p.x-ball.x,p.y-ball.y)<=OrbRadius111+12f)return OrbTouch111.VisibleOrb
    if((action==OrbAction111.Stop||action==OrbAction111.Cancel)&&p.x in 138f..294f&&p.y in 338f..505f)return OrbTouch111.HiddenZone
    if(p.x in 15f..417f&&p.y in OrbSurface111..680f)return OrbTouch111.Water
    return OrbTouch111.Outside
}
// Parent's Initial-pass settings recognizer must defer the bounded sphere zones;
// all other horizontal swipes continue through the existing root implementation.
internal fun orbReserved111(p:OrbPoint111)=p.x in 116f..316f && p.y in 193f..505f
// Local refraction may only sample the same authoritative static frame as
// the underlying renderer. A stale green bitmap may never leak after proof loss.
internal fun orbStaticOn111(actualOn:Boolean,stageOn:Boolean,confirmed:Boolean)=actualOn&&stageOn&&confirmed
internal fun orbStaticOff111(actualOff:Boolean,stageOff:Boolean,disconnected:Boolean)=actualOff&&stageOff&&disconnected
// The measured card can overlap artwork; unmeasured or overlapping controls
// are never claimed by the experimental recognizer.
internal fun orbAreaEligible111(safeInput:Boolean,inArtwork:Boolean,inPanel:Boolean?):Boolean=safeInput && inArtwork && inPanel==false
// A finger still holding a Start must never redirect to another physical route.
internal fun <T> orbRouteStable111(action:OrbAction111,initial:T?,fresh:T?):Boolean =
    action!=OrbAction111.Start || (initial!=null && initial==fresh)
internal fun orbCommand111(action:OrbAction111,touch:OrbTouch111,dx:Float,dy:Float,peak:Float,
    elapsedMs:Long,slop:Float,cancelled:Boolean):Boolean {
    if(cancelled)return false
    val vertical=abs(dy)>abs(dx)*1.30f
    val tap=peak<=slop && elapsedMs<=350L
    return when {
        action==OrbAction111.Start && touch==OrbTouch111.VisibleOrb -> tap || vertical&&dy>=70f
        (action==OrbAction111.Stop||action==OrbAction111.Cancel)&&touch==OrbTouch111.HiddenZone -> vertical&&dy<=-75f
        else -> false
    }
}
internal fun orbDrag111(start:OrbPoint111,dx:Float,dy:Float)=OrbPoint111(
    (start.x+dx*.6f).coerceIn(102f,330f),(start.y+dy).coerceIn(174f,OrbSinkY111))
internal fun orbRippleAspect111(y:Float)=.29f+.39f*((y-OrbSurface111)/326f).coerceIn(0f,1f)
