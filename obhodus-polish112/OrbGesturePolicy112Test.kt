package org.olcbox.app.ui.features.home

import kotlin.math.abs

fun main(){
    var count=0
    fun checkCase(v:Boolean){check(v){"gesture case ${count+1}"};count++}
    for(a in OrbAction111.entries)for(t in OrbTouch111.entries)for(cancel in listOf(false,true)){
        checkCase(orbCommand111(a,t,0f,0f,0f,90L,7f,cancel)==(!cancel&&a==OrbAction111.Start&&t==OrbTouch111.VisibleOrb))
        checkCase(orbCommand111(a,t,2f,110f,112f,440L,7f,cancel)==(!cancel&&a==OrbAction111.Start&&t==OrbTouch111.VisibleOrb))
        checkCase(orbCommand111(a,t,-3f,-110f,112f,450L,7f,cancel)==(!cancel&&(a==OrbAction111.Stop||a==OrbAction111.Cancel)&&t==OrbTouch111.HiddenZone))
        checkCase(!orbCommand111(a,t,115f,1f,115f,230L,7f,cancel))
        checkCase(!orbCommand111(a,t,85f,85f,120f,230L,7f,cancel))
        checkCase(!orbCommand111(a,t,5f,3f,94f,230L,7f,cancel)) // long drag returned to start, not tap
        checkCase(!orbCommand111(a,t,0f,0f,0f,550L,7f,cancel)) // long press
        checkCase(!orbCommand111(a,t,0f,69f,70f,300L,7f,cancel)) // undershot down
        checkCase(!orbCommand111(a,t,0f,-74f,75f,300L,7f,cancel)) // undershot up
    }
    val origin=OrbPoint111(OrbRestX111,OrbRestY111)
    checkCase(orbTouch111(origin,OrbAction111.Start,origin)==OrbTouch111.VisibleOrb)
    val submerged=OrbPoint111(216f,OrbSinkY111)
    val partial=OrbPoint111(216f,380f)
    checkCase(orbTouch111(submerged,OrbAction111.Start,submerged)==OrbTouch111.Water)
    checkCase(orbTouch111(partial,OrbAction111.Start,partial)==OrbTouch111.Water)
    checkCase(orbTouch111(OrbPoint111(216f,340f),OrbAction111.Start,partial)==OrbTouch111.VisibleOrb)
    checkCase(orbRouteStable111(OrbAction111.Start,"LTE","LTE"))
    checkCase(orbRouteStable111(OrbAction111.Start,"Wi-Fi","Wi-Fi"))
    checkCase(!orbRouteStable111(OrbAction111.Start,"LTE","Wi-Fi"))
    checkCase(!orbRouteStable111(OrbAction111.Start,"Wi-Fi","LTE"))
    checkCase(!orbRouteStable111<String>(OrbAction111.Start,null,null))
    checkCase(orbRouteStable111(OrbAction111.Stop,"LTE","Wi-Fi"))
    checkCase(orbAreaEligible111(true,true,false))
    checkCase(!orbAreaEligible111(true,true,true))
    checkCase(!orbAreaEligible111(true,true,null))
    checkCase(!orbAreaEligible111(true,false,false))
    checkCase(!orbAreaEligible111(false,true,false))
    for(actual in listOf(false,true))for(stage in listOf(false,true))for(proof in listOf(false,true)){
        checkCase(orbStaticOn111(actual,stage,proof)==(actual&&stage&&proof))
        checkCase(orbStaticOff111(actual,stage,proof)==(actual&&stage&&proof))
    }
    checkCase(orbTouch111(OrbPoint111(216f,410f),OrbAction111.Stop,origin)==OrbTouch111.HiddenZone)
    checkCase(orbTouch111(OrbPoint111(216f,410f),OrbAction111.None,origin)==OrbTouch111.Water)
    checkCase(orbTouch111(OrbPoint111(216f,760f),OrbAction111.Start,origin)==OrbTouch111.Outside)
    for(width in listOf(320f,432f,1080f,1440f))for(height in listOf(640f,970f,2400f)){
        val k=maxOf(width/432f,height/970f)
        for(p in listOf(origin,OrbPoint111(216f,OrbSurface111),OrbPoint111(23f,670f))){
            val logical=orbLogical111(p.x*k+(width-k*432f)/2,p.y*k+(height-k*970f)/2,width,height)
            checkCase(abs(logical.x-p.x)<.001f&&abs(logical.y-p.y)<.001f)
        }
        checkCase(orbDrag111(origin,10000f,10000f)==OrbPoint111(330f,OrbSinkY111))
        checkCase(orbDrag111(origin,-10000f,-10000f)==OrbPoint111(102f,174f))
    }
    checkCase(OrbSinkY111-OrbRadius111>OrbSurface111)
    checkCase(orbRippleAspect111(OrbSurface111)<orbRippleAspect111(680f))
    for(x in listOf(102f,216f,330f)){
        val surface=orbSurfaceAt111(x);var lastOpacity=1f;var lastDepth=0f
        for(i in 0..140){
            val o=orbOptical111(OrbPoint111(x,surface-OrbRadius111-10f+i))
            checkCase(o.opacity in 0f..1f && o.depth in 0f..1f && o.opacity<=lastOpacity+.00001f && o.depth>=lastDepth-.00001f && o.widthScale in 1f..1.056f && o.heightScale in .859f..1f && o.contactRadius in 0f..OrbRadius111)
            lastOpacity=o.opacity;lastDepth=o.depth
        }
        checkCase(orbOptical111(OrbPoint111(x,OrbRestY111)).opacity==1f)
        checkCase(orbOptical111(OrbPoint111(x,OrbSinkY111)).opacity==0f)
        checkCase(abs(orbOptical111(OrbPoint111(x,surface)).contactRadius-OrbRadius111)<.001f)
        checkCase(surface in OrbSurface111..(OrbSurface111+4f))
    }
    check(count==819)
    println("OBHODUS112_ORB_GESTURE_AND_IMMERSION_PASS $count")
}
