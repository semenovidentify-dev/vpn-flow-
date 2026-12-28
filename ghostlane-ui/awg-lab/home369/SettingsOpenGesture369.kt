package org.olcbox.app.ui.activities

import kotlin.math.abs

internal object SettingsOpenGesture369 {
    enum class Intent { Wait, Reject, Open }
    fun eligible(opening:Boolean,x:Float,y:Float,width:Float,height:Float,edge:Float,top:Float,bottom:Float):Boolean =
        opening && x>=edge && x<=width-edge && y>=top && y<=minOf(height-bottom,height*.58f)
    /** The caller is the measured artwork itself, not the whole display. */
    fun eligibleArtwork(opening:Boolean,x:Float,width:Float,edge:Float):Boolean =
        opening && width>2f*edge && x>=edge && x<=width-edge
    fun intention(dx:Float,dy:Float,slop:Float):Intent {
        if(abs(dy)>slop&&abs(dy)>=abs(dx))return Intent.Reject
        if(dx>slop)return Intent.Reject
        if(-dx>slop&&-dx>=abs(dy)*1.35f)return Intent.Open
        return Intent.Wait
    }
}
