package org.olcbox.app.ui.features.home
import kotlin.math.pow
import kotlin.math.abs
fun main(){
 var checks=0
 val off=ObhodusPhase.Disconnected
 for(wifi in ObhodusPhase.entries)for(lte in ObhodusPhase.entries)
  for(global in ObhodusPhase.entries)for(net in listOf(null,AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte))
   for(wifiReady in listOf(null,false,true))for(lteReady in listOf(false,true))
    for(empty in listOf(null,false,true))for(raised in listOf(false,true))for(blocked in listOf(false,true)){
     val choice=adaptiveChoice369(wifi,lte,global,net,wifiReady,lteReady)
     val setup=setupPresentation376(choice,wifiReady,empty,lteReady)
     val dispatch=setupTap376(setup,blocked)
     val enabled=when(dispatch){
       SetupTap376.OpenConnections->true
       SetupTap376.Ignore->false
       SetupTap376.ExistingAction->choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
     }
     val accent=homeCtaAccent378(raised,enabled,choice,setup)
     if(!enabled)check(!accent)
     if(raised&&enabled&&setup==SetupPresentation376.ConfigureVpn)check(accent)
     if(raised&&enabled&&choice.action in listOf(AdaptiveAction369.Start,AdaptiveAction369.Configure))check(accent)
     if(enabled&&choice.active)check(accent)
     if(!choice.active&&choice.action in listOf(AdaptiveAction369.Cancel,AdaptiveAction369.Wait,AdaptiveAction369.NoNetwork,AdaptiveAction369.Stop)&&setup!=SetupPresentation376.ConfigureVpn)check(!accent)
     checks++
    }
 for(connected in listOf(false,true))for(flow in listOf(false,true))for(visible in listOf(false,true))for(direct in listOf(false,true)){
   val tick=homeDurationTick378(connected,flow,visible,direct)
   check(tick==(!direct&&connected&&(!flow||visible)))
 }
 for(f in listOf(.85f,1f,1.15f,1.3f,1.5f,2f))check(homeStatusHeight378(48f,f)==48f*maxOf(1f,f))
 check(homePressDuration378(true)==90&&homePressDuration378(false)==130)
 var prior=0f
 for(i in 0..100){val alpha=homePressTone378(true,i/100f);check(alpha>=prior&&alpha<=.075001f);check(homePressTone378(false,i/100f)==0f);prior=alpha}
 check(homePressTone378(true,0f)==0f&&abs(homePressTone378(true,1f)-.075f)<.0001f)
 // Actual approved lime D7FF3E and dark-olive 35451E, including pressed tone.
 fun rgb(c:Int)=listOf((c shr 16 and 255)/255.0,(c shr 8 and 255)/255.0,(c and 255)/255.0)
 fun luminance(c:List<Double>)=c.map { if(it<=.04045)it/12.92 else ((it+.055)/1.055).pow(2.4) }.zip(listOf(.2126,.7152,.0722)).sumOf{it.first*it.second}
 val lime=rgb(0xD7FF3E);val ink=rgb(0x35451E);val pressed=lime.zip(ink).map{(a,b)->a*.925+b*.075}
 val baseContrast=(luminance(lime)+.05)/(luminance(ink)+.05)
 val pressContrast=(luminance(pressed)+.05)/(luminance(ink)+.05)
 check(baseContrast>4.5&&pressContrast>4.5)
 println("RC8_HOME_STATUS_NO_TIMER_CTA_ACCENT_PRESS_STATE_MATRIX_PASS $checks")
 println("RC8_APPROVED_LIME_TEXT_CONTRAST_BASE_PRESS ${"%.2f".format(baseContrast)} ${"%.2f".format(pressContrast)}")
}
