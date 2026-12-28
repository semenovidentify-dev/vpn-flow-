package org.olcbox.app.vpn.service.engine

import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.widget.Toast
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.collect
import org.olcbox.app.vpn.service.OlcboxVpnActions

/** BIND_QUICK_SETTINGS_TILE restricts callers to the platform; no new
 * broadcast receiver or untrusted parameter. Only on-screen observation. */
abstract class ObhodusRouteTileLab:TileService(){
 protected abstract val wifi:Boolean
 private var listening:CoroutineScope?=null
 private val cm by lazy{getSystemService(ConnectivityManager::class.java)}
 private var networkRegistered=false
 private val callback=object:ConnectivityManager.NetworkCallback(){
  override fun onAvailable(network:Network){refresh()}
  override fun onLost(network:Network){refresh()}
  override fun onCapabilitiesChanged(network:Network,caps:NetworkCapabilities){refresh()}
 }
 private val state get()=if(wifi)AwgControlLab.state.value else AwgControlLab.rtcState.value
 override fun onStartListening(){
  super.onStartListening();releaseObservers()
  val observer=CoroutineScope(SupervisorJob()+Dispatchers.Main.immediate)
  listening=observer
  observer.launch{(if(wifi)AwgControlLab.state else AwgControlLab.rtcState).collect{refresh()}}
  networkRegistered=runCatching{
   cm.registerNetworkCallback(NetworkRequest.Builder().addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
    .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET).build(),callback);true
  }.getOrDefault(false)
  refresh()
 }
 private fun releaseObservers(){
  listening?.cancel();listening=null
  if(networkRegistered){runCatching{cm.unregisterNetworkCallback(callback)};networkRegistered=false}
 }
 override fun onStopListening(){releaseObservers();super.onStopListening()}
 override fun onDestroy(){releaseObservers();super.onDestroy()}
 private fun refresh(){
  val l=listening ?: return
  l.launch{
   val tile=qsTile?:return@launch
   val s=state
   val correct=AwgControlLab.correctPhysicalNetwork(this@ObhodusRouteTileLab,wifi)
   tile.label=if(wifi)"Обходус Wi-Fi"else"Обходус LTE"
   tile.state=when(s){
    AwgControlLab.State.Active->Tile.STATE_ACTIVE
    AwgControlLab.State.Starting,AwgControlLab.State.Held->Tile.STATE_INACTIVE
    else->if(correct)Tile.STATE_INACTIVE else Tile.STATE_UNAVAILABLE
   }
   if(android.os.Build.VERSION.SDK_INT>=29)tile.subtitle=when(s){
    AwgControlLab.State.Active->"Подключено"
    AwgControlLab.State.Starting->"Подключаем…"
    AwgControlLab.State.Held->"Пауза"
    else->if(correct)"Выключено"else if(wifi)"Нет Wi-Fi"else"Нет LTE"
   }
   tile.updateTile()
  }
 }
 override fun onClick(){
  super.onClick()
  val s=state
  if(s==AwgControlLab.State.Starting||s==AwgControlLab.State.Active||s==AwgControlLab.State.Held){
   runCatching{startService(Intent().apply{
    setClassName(packageName,OlcboxVpnActions.SERVICE_CLASS_NAME);action=OlcboxVpnActions.ACTION_STOP_VPN
   })}
  }else if(!AwgControlLab.request(this,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE))
   Toast.makeText(this,if(wifi)"Откройте настройки AmneziaWG"else"Подключитесь к LTE и разрешите VPN",Toast.LENGTH_SHORT).show()
  refresh()
 }
}
class ObhodusWifiTileLab:ObhodusRouteTileLab(){override val wifi=true}
class ObhodusLteTileLab:ObhodusRouteTileLab(){override val wifi=false}
