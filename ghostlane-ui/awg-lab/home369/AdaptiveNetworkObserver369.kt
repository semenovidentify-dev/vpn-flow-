package org.olcbox.app.vpn.service.engine

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.os.Build
import android.os.Handler
import android.os.Looper
import org.olcbox.app.ui.features.home.ObserverEpoch369

/** Main-thread lifetime; callbacks carry only a wake-up, never a network choice.
 * Default callbacks may refer to a VPN; recomputation always uses the existing
 * physical selector. Distinct consumer snapshots prevent duplicate rendering. */
internal class AdaptiveNetworkObserver369(context:Context,private val changed:()->Unit){
 private val cm=context.getSystemService(ConnectivityManager::class.java)
 private val handler=Handler(Looper.getMainLooper())
 private val epoch=ObserverEpoch369()
 private var physical:ConnectivityManager.NetworkCallback?=null
 private var default:ConnectivityManager.NetworkCallback?=null
 private fun callback(token:Long)=object:ConnectivityManager.NetworkCallback(){
  private fun event(){handler.post{if(epoch.isCurrent(token))changed()}}
  override fun onAvailable(network:Network){event()}
  override fun onLost(network:Network){event()}
  override fun onCapabilitiesChanged(network:Network,caps:NetworkCapabilities){event()}
 }
 fun start(){
  check(Looper.myLooper()==Looper.getMainLooper())
  if(epoch.listening)return
  val token=epoch.open()
  try{
   val manager=checkNotNull(cm)
   val p=callback(token)
   manager.registerNetworkCallback(NetworkRequest.Builder().addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
      .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(),p)
   physical=p
   if(Build.VERSION.SDK_INT>=Build.VERSION_CODES.N){
     val d=callback(token);manager.registerDefaultNetworkCallback(d);default=d
   }
  }catch(_:RuntimeException){stop()}
  // Even if callbacks are unavailable, entry and tap use a fresh read.
  changed()
 }
 fun stop(){
  check(Looper.myLooper()==Looper.getMainLooper())
  epoch.close()
  physical?.let{runCatching{cm?.unregisterNetworkCallback(it)}};physical=null
  default?.let{runCatching{cm?.unregisterNetworkCallback(it)}};default=null
 }
}
