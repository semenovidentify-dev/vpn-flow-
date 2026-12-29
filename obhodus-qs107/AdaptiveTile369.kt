package org.olcbox.app.vpn.service.engine

import android.os.SystemClock
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.widget.Toast
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collect
import org.olcbox.app.vpn.service.OlcboxVpnState
import org.olcbox.app.ui.features.home.*

/** Retains the installed LTE ComponentName via ObhodusLteTileLab subclass.
 * Only the open shade observes state. A bounded dispatch gap is not VPN proof. */
abstract class AdaptiveTile369:TileService(){
 private companion object {
  // Process-only receipt of a successful stop dispatch; never a service action.
  val stopping107=MutableStateFlow<StopDispatch107?>(null)
 }
 private var listening:CoroutineScope?=null
 private var lastChoice:Triple<AdaptiveChoice369,Boolean,ObhodusPhase>?=null
 private var lastPresentation:TilePresentation107?=null
 private var monitor:AdaptiveNetworkObserver369?=null
 private var profiles:Pair<Boolean,Boolean>?=null
 private var refreshJob:Job?=null
 private var deadlineJob:Job?=null
 private var deadline107:Long?=null
 private fun tileChoice():AdaptiveChoice369 {
  val choice=AdaptiveRouteControl369.snapshot(this)
  if(choice.action!=AdaptiveAction369.Start)return choice
  val keys=profiles?:return choice.copy(action=AdaptiveAction369.Wait)
  val configured=if(choice.route==AdaptiveRoute369.Wifi)keys.first else keys.second
  return if(configured)choice else choice.copy(action=AdaptiveAction369.Configure)
 }
 override fun onStartListening(){
  super.onStartListening();release()
  val observer=CoroutineScope(SupervisorJob()+Dispatchers.Main.immediate);listening=observer
  // One profile read per listening period, never on a capabilities callback
  // or on the main looper. The service validates again at admission.
  observer.launch {
   val result=withContext(Dispatchers.IO){
    val app=applicationContext
    val wifi=runCatching{AwgLabBackendAccess.backend?.hasProfile(app)==true}.getOrDefault(false)
    val rtc=runCatching{
     val bundle=org.olcbox.app.data.datasource.AndroidLocations.repository(app).getBundle()
     bundle.locations.any{it.storageId==bundle.activeLocationId &&
       it.location.kind==org.olcbox.app.net.LocationKind.Olcrtc && it.location.isComplete()}
    }.getOrDefault(false)
    wifi to rtc
   }
   if(listening===observer){profiles=result;refresh()}
  }
  observer.launch{AwgControlLab.state.collect{refresh()}}
  observer.launch{AwgControlLab.rtcState.collect{refresh()}}
  observer.launch{OlcboxVpnState.status.collect{refresh()}}
  observer.launch{OlcboxVpnState.systemVpnMode.collect{refresh()}}
  observer.launch{AdaptiveRouteControl369.startDispatch107.collect{refresh()}}
  observer.launch{stopping107.collect{refresh()}}
  monitor=AdaptiveNetworkObserver369(this){refresh()}.also{it.start()}
  refresh()
 }
 private fun release(){listening?.cancel();listening=null;lastChoice=null;lastPresentation=null
  profiles=null;refreshJob=null;deadlineJob=null;deadline107=null;monitor?.stop();monitor=null}
 override fun onStopListening(){release();super.onStopListening()}
 override fun onDestroy(){release();super.onDestroy()}
 private fun refresh(){
  val l=listening?:return
  if(refreshJob?.isActive==true)return
  refreshJob=l.launch(Dispatchers.Main){
   if(listening===l)renderNow107()
  }
 }
 // The only timeout runs while the shade is listening, once per dispatch deadline.
 private fun watchDeadline107(next:Long?,now:Long){
  val l=listening?:return
  if(next==deadline107)return
  deadlineJob?.cancel();deadline107=next
  deadlineJob=next?.let{at->l.launch {
   delay((at-now).coerceAtLeast(1L))
   if(listening===l&&deadline107==at){deadline107=null;refresh()}
  }}
 }
 private fun currentPresentation107(s:AdaptiveChoice369,managed:Boolean,phase:ObhodusPhase,now:Long):TilePresentation107 {
  val start=AdaptiveRouteControl369.startDispatch107.value
  var stop=stopping107.value
  if(stop!=null&&(!stopDispatchCurrent107(stop,s,phase,now)||managed)){
   stopping107.compareAndSet(stop,null);stop=null
  }
  val deadline=listOfNotNull(start?.deadline,stop?.deadline).filter{it>now}.minOrNull()
  watchDeadline107(deadline,now)
  return tilePresentation107(s,phase,managed,start,stop,now)
 }
 private fun renderNow107(){
  if(listening==null)return
  val tile=qsTile?:return
  val s=tileChoice()
  val managed=AdaptiveRouteControl369.systemManaged()
  val phase=AdaptiveRouteControl369.globalPhase(OlcboxVpnState.status.value)
  val presentation=currentPresentation107(s,managed,phase,SystemClock.elapsedRealtime())
  val rendered=Triple(s,managed,phase)
  if(lastPresentation==presentation){lastChoice=rendered;return}
  tile.label="Обходус"
  tile.state=when(presentation.state){
   TileState107.Active->Tile.STATE_ACTIVE
   TileState107.Inactive->Tile.STATE_INACTIVE
   TileState107.Unavailable->Tile.STATE_UNAVAILABLE
  }
  if(android.os.Build.VERSION.SDK_INT>=29)tile.subtitle=presentation.subtitle
  tile.updateTile()
  lastChoice=rendered;lastPresentation=presentation
 }
 override fun onClick(){
  super.onClick()
  // Recompute physical route and both owners at the moment of interaction.
  val now=tileChoice()
  val shown=lastChoice
  val managed=AdaptiveRouteControl369.systemManaged()
  val phase=AdaptiveRouteControl369.globalPhase(OlcboxVpnState.status.value)
  val fresh=currentPresentation107(now,managed,phase,SystemClock.elapsedRealtime())
  // Ignore rapid duplicate taps while the actual tile is unavailable, rather than
  // converting an old connect tap into a stop or sending a second command.
  if(lastPresentation?.clickable==false||!fresh.clickable){renderNow107();return}
  if(shown==null||shown.second||managed||!adaptiveTap369(shown.first,now)){
   renderNow107();Toast.makeText(this,"Состояние изменилось — нажмите ещё раз",Toast.LENGTH_SHORT).show();return
  }
  if(now.action==AdaptiveAction369.Configure){
    Toast.makeText(this,"Откройте «Подключения» и добавьте ключ",Toast.LENGTH_SHORT).show()
    return
  }
  val ok=when(now.action){
    AdaptiveAction369.Stop,AdaptiveAction369.Cancel->AdaptiveRouteControl369.stop(this).also{accepted->
     if(accepted)stopping107.value=StopDispatch107(now.route,SystemClock.elapsedRealtime()+TILE_DISPATCH_WINDOW_107)
    }
    AdaptiveAction369.Start->AdaptiveRouteControl369.start(this,now.route==AdaptiveRoute369.Wifi)
    else->false
  }
  if(!ok)Toast.makeText(this,"Проверьте сеть и настройки Обходуса",Toast.LENGTH_SHORT).show()
  // TileService.onClick runs on the main thread: publish accepted dispatch now,
  // not in a coalesced refresh waiting for service ownership to materialise.
  renderNow107()
 }
}
