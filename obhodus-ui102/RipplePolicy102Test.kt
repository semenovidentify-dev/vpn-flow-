package org.olcbox.app.ui.features.home
fun main(){
 var n=0
 for(g in ObhodusPhase.entries)for(w in ObhodusPhase.entries)for(l in ObhodusPhase.entries)for(requested in listOf(false,true)){
  val terminal=stopTerminal102(g,w,l)
  val presented=stopPresentation102(requested,g,w,l)
  val choice=adaptiveChoice369(w,l,presented,AdaptiveRoute369.Wifi,true,true)
  if(requested&&!terminal){check(presented==ObhodusPhase.Stopping);check(choice.action==AdaptiveAction369.Wait&&!choice.active)}
  if(!requested||terminal)check(presented==g)
  n++
 }
 for(actual in RingMode37.entries)for(old in RippleStage102.entries)for(visible in listOf(false,true))
  for(reduced in listOf(false,true))for(ready in listOf(false,true)){
   val stage=rippleNext102(actual,old,visible,reduced,ready)
   if(!visible||reduced)check(stage in setOf(RippleStage102.Off,RippleStage102.PendingStill,RippleStage102.On))
   if(actual!=RingMode37.On)check(rippleNeutral102(actual,stage))
   if(stage==RippleStage102.Returning)check(rippleNeutral102(actual,stage))
   if(actual==RingMode37.On&&old==RippleStage102.Pending&&visible&&!reduced)check(stage==if(ready)RippleStage102.Finishing else RippleStage102.OnBlend)
   for(from in RippleStage102.entries)for(pending in listOf(false,true)){
    if(!visible||reduced)check(!rippleNeedsAtlas102(visible,stage,from,pending))
    n++
   }
  }
 check(rippleNext102(RingMode37.Off,RippleStage102.Pending,true,false,true)==RippleStage102.Returning)
 check(rippleNext102(RingMode37.Off,RippleStage102.On,true,false,true)==RippleStage102.Returning)
 check(rippleNext102(RingMode37.Pending,RippleStage102.Returning,true,false,true)==RippleStage102.Returning)
 check(rippleAfterReturn102(RingMode37.Pending)==RippleStage102.Pending)
 check(rippleAfterReturn102(RingMode37.On)==RippleStage102.OnBlend)
 check(rippleAfterReturn102(RingMode37.Off)==RippleStage102.Off)
 var last=0f
 for(ms in 0..260){
  val a=rippleReturnAlpha102(ms.toFloat());check(a>=last&&a in 0f..1f);last=a;n++
 }
 check(last==1f);last=0f
 for(ms in 0..240){
  val a=rippleOnBlendAlpha102(ms.toFloat());check(a>=last&&a in 0f..1f);last=a;n++
 }
 check(last==1f)
 println("OBHODUS102_STOP_MIXED_STATE_RIPPLE_RETURN_FAST_PROOF_LIFECYCLE_MATRIX_PASS $n")
}
