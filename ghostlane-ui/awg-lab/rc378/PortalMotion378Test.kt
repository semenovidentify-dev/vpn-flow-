package org.olcbox.app.ui.features.home
import kotlin.math.abs
fun main(){
 val P=RingMode37.Pending;val O=RingMode37.Off;val N=RingMode37.On
 var checks=0
 for(start in listOf(0f,15f,90f,170f,269f,270f)){
  var prior=start
  val millis=(3600*((270f-start)/270f)).toInt().coerceAtLeast(1)
  for(i in 0..100){
   val t=i/100f;val a=portalPendingAngle378(start,t)
   check(a>=prior-.001f&&a<=270f)
   val draw=portalDraw378(P,RingObservation37(P,a),0f,0f,true)
   check(draw.angle<=270f&&draw.onMix==0f)
   prior=a;checks++
  }
  check(portalPendingVelocity378(start,millis,0f)==0f)
  check(portalPendingVelocity378(start,millis,1f)==0f)
 }
 for(i in 0..100){
  val phase=i/100f
  val hold=portalDraw378(P,RingObservation37(P,270f),0f,phase,true)
  check(hold.angle==270f&&hold.onMix==0f&&hold.highlightStart+hold.highlightSweep<=270.001f)
  if(i==0||i==100){check(hold.highlightAlpha<.0001f);check(abs(hold.glowAlpha-1f)<.0001f)}
  if(i in 1..99)check(hold.highlightAlpha>0f)
  val hidden=portalDraw378(P,RingObservation37(P,270f),0f,phase,false)
  check(hidden.highlightAlpha==0f&&hidden.glowAlpha==1f)
  val cancelled=portalDraw378(O,RingObservation37(N,350f),.8f,phase,true)
  check(cancelled.angle==0f&&cancelled.warmMix==0f&&cancelled.onMix==0f&&cancelled.glowAlpha==0f)
  checks++
 }
 for(start in listOf(0f,15f,70f,150f,240f,270f)){
  for(velocity in listOf(0f,30f,75f,110f)){
   val ms=portalFinishDuration378(start);check(ms in 600..900)
   val dt=.0001f*ms/1000f
   val initialSlope=(portalFinishAngle378(start,velocity,ms,.0001f)-start)/dt
   val finalSlope=(360f-portalFinishAngle378(start,velocity,ms,.9999f))/dt
   check(abs(initialSlope-velocity)<3f&&abs(finalSlope)<3f){"$start $velocity slopes $initialSlope $finalSlope"}
   for(phase in listOf(0f,.3f,.6f,.99f)){
    val pending=portalDraw378(P,RingObservation37(P,start),0f,phase,true)
    val proof=portalDraw378(N,RingObservation37(P,start),0f,phase,true)
    check(pending==proof)
    var prior=start;var priorMix=0f
    for(i in 0..100){
     val t=i/100f;val angle=portalFinishAngle378(start,velocity,ms,t)
     check(angle>=prior-.001f&&angle<=360f)
     // Early confirmations never invent a held cue before the actual cap.
     val drift=if(start>=270f)portalPhase378(phase+t*ms/PortalHoldCycleMillis378) else 0f
     val visible=portalDraw378(N,RingObservation37(N,angle),t,drift,true)
     check(visible.onMix>=priorMix-.001f&&visible.onMix in 0f..1f)
     if(i==0){check(angle==start);check(visible.onMix==0f)}
     if(i==100){check(angle==360f);check(visible.onMix==1f&&visible.glowAlpha==0f&&visible.highlightAlpha==0f)}
     prior=angle;priorMix=visible.onMix;checks++
    }
   }
  }
 }
 val reduced=ringObserve37(RingObservation37(P,125f),N,true,true)
 val hidden=ringObserve37(RingObservation37(P,125f),N,false,false)
 check(reduced.angle==360f&&hidden.angle==360f)
 check(!ringMayAnimate37(P,false,false)&&!ringMayAnimate37(P,true,true))
 check(portalDraw378(N,hidden,1f,0f,false).onMix==1f)
 check(portalDraw378(P,RingObservation37(N,360f),1f,.5f,true).angle==0f)
 println("RC8_PORTAL_PENDING_CAP_INDETERMINATE_CONFIRM_BLEND_CANCEL_REDUCED_PASS $checks")
}
