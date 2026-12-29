package org.olcbox.app.ui.features.home
import kotlin.math.pow
private fun luminance103(c:Long):Double{
 fun f(n:Int):Double{val x=n/255.0;return if(x<=.04045)x/12.92 else ((x+.055)/1.055).pow(2.4)}
 return .2126*f(((c shr 16) and 255).toInt())+.7152*f(((c shr 8) and 255).toInt())+.0722*f((c and 255).toInt())
}
private fun contrast103(a:Long,b:Long):Double{
 val x=luminance103(a);val y=luminance103(b);return (maxOf(x,y)+.05)/(minOf(x,y)+.05)
}
private fun pressed103(surface:Long,ink:Long):Long{
 fun c(s:Int)=((((surface shr s) and 255)*.925+((ink shr s) and 255)*.075).toInt().toLong() shl s)
 return c(16) or c(8) or c(0)
}
fun main(){
 var n=0
 val routes=listOf(null,AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte,AdaptiveRoute369.Legacy)
 for(a in AdaptiveAction369.entries)for(route in routes)for(active in listOf(false,true))
  for(failed in listOf(false,true))for(setup in SetupPresentation376.entries)
  for(raised in listOf(false,true))for(eligible in listOf(false,true))for(stopping in listOf(false,true))
  for(blocked in listOf(false,true))for(system in listOf(false,true)){
   val choice=AdaptiveChoice369(route,a,active,failed)
   val p=homeCtaPresentation103(raised,eligible,choice,setup,stopping,blocked,system)
   val allowed=!blocked&&!system
   check(p.enabled==(eligible&&allowed&&!stopping))
   check(p.stopLabel==(allowed&&stopping))
   if(raised&&allowed&&(active||a==AdaptiveAction369.Cancel||stopping))check(p.tone==CtaTone103.LightSecondary)
   if(blocked||system)check(p.tone==CtaTone103.Neutral&&!p.enabled&&!p.pressVisual)
   if(raised&&allowed&&stopping)check(p.tone==CtaTone103.LightSecondary&&!p.enabled&&p.pressVisual)
   if(raised&&allowed&&!stopping&&!active&&a==AdaptiveAction369.Start&&eligible)check(p.tone==CtaTone103.Lime)
   if(!raised)check(p.tone!=CtaTone103.LightSecondary)
   n++
  }
 // Exact direct user tap trace: confirmed active -> mixed flows after accepted
 // STOP request -> genuine Stopping -> terminal configured route.
 for(route in listOf(AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)){
  val active=AdaptiveChoice369(route,AdaptiveAction369.Stop,active=true)
  val ac=homeCtaPresentation103(true,true,active,SetupPresentation376.Existing,false,false,false)
  check(ac.tone==CtaTone103.LightSecondary&&ac.enabled)
  for(g in ObhodusPhase.entries)for(w in ObhodusPhase.entries)for(l in ObhodusPhase.entries){
   if(stopTerminal102(g,w,l))continue
   val phase=stopPresentation102(true,g,w,l)
   val ch=adaptiveChoice369(w,l,phase,route,true,true)
   check(ch.action==AdaptiveAction369.Wait&&phase==ObhodusPhase.Stopping)
   val p=homeCtaPresentation103(true,false,ch,SetupPresentation376.Existing,true,false,false)
   check(p.tone==ac.tone&&!p.enabled&&p.stopLabel&&p.pressVisual)
   n++
  }
  val terminal=adaptiveChoice369(ObhodusPhase.Disconnected,ObhodusPhase.Disconnected,ObhodusPhase.Disconnected,route,true,true)
  val t=homeCtaPresentation103(true,true,terminal,SetupPresentation376.Existing,false,false,false)
  check(t.tone==CtaTone103.Lime&&t.enabled&&!t.stopLabel)
  val pending=homeCtaPresentation103(true,true,AdaptiveChoice369(route,AdaptiveAction369.Cancel),SetupPresentation376.Existing,false,false,false)
  check(pending.tone==CtaTone103.LightSecondary&&pending.enabled&&!pending.stopLabel)
 }
 val ink=CtaInkArgb103;val lime=0xFFD7FF3E;val white=CtaSecondaryArgb103
 for(surface in listOf(lime,white))check(contrast103(surface,ink)>=4.5&&contrast103(pressed103(surface,ink),ink)>=4.5)
 check(ctaSurfaceDuration103(true,CtaTone103.Lime)==160&&ctaSurfaceDuration103(true,CtaTone103.LightSecondary)==160)
 check(ctaSurfaceDuration103(false,CtaTone103.Lime)==0&&ctaSurfaceDuration103(true,CtaTone103.Neutral)==0)
 println("OBHODUS103_CTA_STEADY_WHITE_STOP_LIME_TERMINAL_CONTRAST_MATRIX_PASS $n")
}
