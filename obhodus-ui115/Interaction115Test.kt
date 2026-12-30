package org.olcbox.app.ui.features.home
import org.olcbox.app.vpn.service.engine.*
fun main(){
 var n=0
 fun c(ok:Boolean){check(ok);n++}
 for(a in AdaptiveAction369.entries)for(setup in SetupTap376.entries)for(enabled in listOf(false,true)){
  val expect=if(!enabled||setup!=SetupTap376.ExistingAction)null else when(a){
   AdaptiveAction369.Start->ObhodusPhase.Connecting
   AdaptiveAction369.Stop,AdaptiveAction369.Cancel->ObhodusPhase.Stopping
   else->null
  }
  c(homeCtaHaptic115(a,setup,enabled)==expect)
 }
 for(route in listOf(AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)){
  val p=HapticPending115(route,100L)
  c(observeHaptic115(p,ObhodusPhase.Connected,true,true,route,449L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Connected,true,true,route,450L)==HapticResult115(null,true))
  c(observeHaptic115(null,ObhodusPhase.Connected,true,true,route,451L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Connected,true,false,route,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Connected,false,true,route,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Connected,true,true,route,45101L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Connected,true,true,if(route==AdaptiveRoute369.Wifi)AdaptiveRoute369.Lte else AdaptiveRoute369.Wifi,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Reconnecting,false,true,route,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Stopping,false,true,route,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Failed,false,true,route,450L)==HapticResult115(null,false))
  c(observeHaptic115(p,ObhodusPhase.Disconnected,false,true,route,150L).next==p)
  val pending=observeHaptic115(p,ObhodusPhase.Connecting,false,true,route,200L).next
  c(pending?.sawPending==true)
  c(observeHaptic115(pending,ObhodusPhase.Disconnected,false,true,route,600L).next==null)
 }
 val statuses=listOf("Подключено","Выключено","Подключение…","Отключение…","Переподключение…","Управляется системой","Нет сети","Ожидание","Добавьте ключ","Ошибка")
 for(state in TileState107.entries)for(status in statuses)for(route in listOf(null,AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)){
  val p=TilePresentation107(route,state,status)
  val expect=if(state==TileState107.Active)TileIcon115.On else if(state==TileState107.Unavailable&&status in listOf("Подключение…","Отключение…","Переподключение…"))TileIcon115.Pending else TileIcon115.Off
  c(tileIcon115(p)==expect)
  for(anim in listOf(false,true)){
   val name=tileIconResource115(expect,anim)
   c(name==when(expect){TileIcon115.Off->"obhodus_qs_lte_lab";TileIcon115.Pending->if(anim)"obhodus_qs_pending_motion115"else "obhodus_qs_pending115";TileIcon115.On->if(anim)"obhodus_qs_on_motion115"else "obhodus_qs_on115"})
  }
  c(p.fullSubtitle115.endsWith(status))
 }
 c(TilePresentation107(AdaptiveRoute369.Wifi,TileState107.Inactive,"Выключено").subtitle=="Wi-Fi · Выкл.")
 c(TilePresentation107(AdaptiveRoute369.Lte,TileState107.Active,"Подключено").subtitle=="LTE · Вкл.")
 c(ctaSurfaceDuration103(true,CtaTone103.Lime)==220)
 c(ctaSurfaceDuration103(true,CtaTone103.LightSecondary)==220)
 c(ctaSurfaceDuration103(true,CtaTone103.Neutral)==0)
 for(changed in listOf(false,true))for(visible in listOf(false,true))c(statusReveal115(changed,visible)==(changed&&visible))
 println("OBHODUS115_HAPTIC_QS_STATE_CTA_TRANSITION_PASS "+n)
}
