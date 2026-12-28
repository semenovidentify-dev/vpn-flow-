package org.olcbox.app.vpn.service.engine

import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.widget.Toast
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.collect
import org.olcbox.app.vpn.service.OlcboxVpnState
import org.olcbox.app.ui.features.home.*

/** Retains the installed LTE ComponentName via ObhodusLteTileLab subclass.
 * No active-tile metadata, boot callbacks, timer, service or persistent observer. */
abstract class AdaptiveTile369:TileService(){
 private var listening:CoroutineScope?=null
 private var lastChoice:Pair<AdaptiveChoice369,Boolean>?=null
 private var monitor:AdaptiveNetworkObserver369?=null
 override fun onStartListening(){
  super.onStartListening();release()
  val observer=CoroutineScope(SupervisorJob()+Dispatchers.Main.immediate);listening=observer
  observer.launch{AwgControlLab.state.collect{refresh()}}
  observer.launch{AwgControlLab.rtcState.collect{refresh()}}
  observer.launch{OlcboxVpnState.status.collect{refresh()}}
  observer.launch{OlcboxVpnState.systemVpnMode.collect{refresh()}}
  monitor=AdaptiveNetworkObserver369(this){refresh()}.also{it.start()}
  refresh()
 }
 private fun release(){listening?.cancel();listening=null;lastChoice=null
  monitor?.stop();monitor=null}
 override fun onStopListening(){release();super.onStopListening()}
 override fun onDestroy(){release();super.onDestroy()}
 private fun refresh(){
  val l=listening?:return
  l.launch{
   if(listening!==l)return@launch
   val tile=qsTile?:return@launch
   val s=AdaptiveRouteControl369.snapshot(this@AdaptiveTile369)
   val managed=AdaptiveRouteControl369.systemManaged()
   if(lastChoice==(s to managed))return@launch
   lastChoice=s to managed
   val route=when(s.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->""}
   tile.label="Обходус"
   tile.state=when{ s.active->Tile.STATE_ACTIVE
    managed||s.action==AdaptiveAction369.NoNetwork||s.action==AdaptiveAction369.Wait->Tile.STATE_UNAVAILABLE
    else->Tile.STATE_INACTIVE }
   if(android.os.Build.VERSION.SDK_INT>=29){
    val status=when{
     managed->"Управляется системой"
     s.failed->"Ошибка"
     s.active->"Подключено"
     s.action==AdaptiveAction369.Cancel->"Подключаем…"
     s.action==AdaptiveAction369.NoNetwork->"Нет сети"
     s.action==AdaptiveAction369.Wait->"Ожидание"
     else->"Выключено"
    }
    tile.subtitle=if(route.isEmpty())status else "$route · $status"
   }
   tile.updateTile()
  }
 }
 override fun onClick(){
  super.onClick()
  // Recompute physical route and both owners at the moment of interaction.
  val now=AdaptiveRouteControl369.snapshot(this)
  val shown=lastChoice?.first
  if(shown!=null&&!adaptiveTap369(shown,now)){
    refresh();Toast.makeText(this,"Состояние изменилось — нажмите ещё раз",Toast.LENGTH_SHORT).show();return
  }
  val ok=when(now.action){
    AdaptiveAction369.Stop,AdaptiveAction369.Cancel->AdaptiveRouteControl369.stop(this)
    AdaptiveAction369.Start->AdaptiveRouteControl369.start(this,now.route==AdaptiveRoute369.Wifi)
    else->false
  }
  if(!ok)Toast.makeText(this,"Проверьте сеть и настройки Обходуса",Toast.LENGTH_SHORT).show()
  refresh()
 }
}
