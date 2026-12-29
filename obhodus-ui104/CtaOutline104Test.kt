package org.olcbox.app.ui.features.home
fun main(){
 var n=0
 for(t in CtaTone103.entries)for(raised in listOf(false,true))for(active in listOf(false,true))
  for(stopping in listOf(false,true))for(origin in listOf(null,false,true))for(prev in listOf(false,true))
  for(blocked in listOf(false,true))for(system in listOf(false,true)){
   val b=ctaBorderTone104(t,raised,active,stopping,origin,prev,blocked,system)
   val expected=raised&&!blocked&&!system&&(active||stopping&&(origin?:prev))
   if(t==CtaTone103.LightSecondary)check(b==(if(expected)BorderTone104.MutedLimeOutline else BorderTone104.NeutralSecondary))
   if(t==CtaTone103.Lime)check(b==BorderTone104.LimePrimary)
   if(t==CtaTone103.Neutral)check(b==BorderTone104.NeutralDisabled)
   n++
  }
 for(route in listOf(AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)){
  val ac=AdaptiveChoice369(route,AdaptiveAction369.Stop,active=true)
  val active=homeCtaPresentation103(true,true,ac,SetupPresentation376.Existing,false,false,false)
  val a=ctaBorderTone104(active.tone,true,true,false,null,true,false,false)
  check(a==BorderTone104.MutedLimeOutline)
  for(g in ObhodusPhase.entries)for(w in ObhodusPhase.entries)for(l in ObhodusPhase.entries){
   if(stopTerminal102(g,w,l))continue
   val phase=stopPresentation102(true,g,w,l)
   val choice=adaptiveChoice369(w,l,phase,route,true,true)
   val pending=homeCtaPresentation103(true,false,choice,SetupPresentation376.Existing,true,false,false)
   check(!pending.enabled&&pending.stopLabel&&pending.tone==active.tone)
   check(ctaBorderTone104(pending.tone,true,false,true,true,false,false,false)==a)
   // Accepted Cancel is explicitly not an active Stop, even if a stale
   // previous active observation survives a mixed state.
   check(ctaBorderTone104(pending.tone,true,false,true,false,true,false,false)==BorderTone104.NeutralSecondary)
   n++
  }
  val terminal=adaptiveChoice369(ObhodusPhase.Disconnected,ObhodusPhase.Disconnected,ObhodusPhase.Disconnected,route,true,true)
  val t=homeCtaPresentation103(true,true,terminal,SetupPresentation376.Existing,false,false,false)
  check(t.tone==CtaTone103.Lime&&t.enabled)
  check(ctaBorderTone104(t.tone,true,false,false,null,false,false,false)==BorderTone104.LimePrimary)
  check(ctaSurfaceDuration103(true,active.tone)==160&&ctaSurfaceDuration103(true,t.tone)==160)
 }
 println("OBHODUS104_OUTLINE_ACTIVE_STOP_CANCEL_TERMINAL_MATRIX_PASS $n")
}
