package org.olcbox.app.ui.activities

import kotlin.math.abs

internal object SettingsOpenGesture369 {
    enum class Intent { Wait, Reject, Open }
    data class Bounds(val left:Float,val top:Float,val right:Float,val bottom:Float)
    /** All coordinates in root space. Trim the visible overlapping glass plate,
     * the real Android system gesture insets plus inner margin, and small side
     * margins on a tablet's centered art. No screen-height fraction cutoff. */
    fun measuredBounds(rootLeft:Float,rootRight:Float,art:Bounds,
        systemLeft:Float,systemRight:Float,edge:Float,insetMargin:Float,panelOverlap:Float):Bounds=Bounds(
        maxOf(art.left+edge,rootLeft+maxOf(edge,systemLeft+insetMargin)),art.top,
        minOf(art.right-edge,rootRight-maxOf(edge,systemRight+insetMargin)),art.bottom-panelOverlap)
    fun eligible(opening:Boolean,x:Float,y:Float,bounds:Bounds):Boolean=opening&&
        bounds.right>bounds.left&&bounds.bottom>bounds.top&&
        x>=bounds.left&&x<=bounds.right&&y>=bounds.top&&y<=bounds.bottom
    /** Absolute motion survives coalesced pointer events while the first
     * settings frame is being composed. Release uses its own final position. */
    fun fraction(dx:Float,slop:Float,width:Float):Float =
        (1f+(dx+slop)/width.coerceAtLeast(1f)).coerceIn(0f,1f)
    /** Opening is already direction-qualified and artwork-only. A deliberate
     * 40dp displacement may open without a reliable velocity sample. Preserve
     * cancellation and fast reverse rejection; no accidental tiny pulls. */
    fun shouldCommitOpening(progress:Float,travelDp:Float,velocityDp:Float,cancelled:Boolean):Boolean {
        if(cancelled||velocityDp< -450f)return false
        return progress>=.12f||travelDp>=40f||(travelDp>=16f&&velocityDp>=450f)
    }
    fun intention(dx:Float,dy:Float,slop:Float):Intent {
        if(abs(dy)>slop&&abs(dy)>=abs(dx))return Intent.Reject
        if(dx>slop)return Intent.Reject
        if(-dx>slop&&-dx>=abs(dy)*1.35f)return Intent.Open
        return Intent.Wait
    }
}
