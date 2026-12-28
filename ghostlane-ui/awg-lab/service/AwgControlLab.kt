package org.olcbox.app.vpn.service.engine

import android.content.Context
import android.content.Intent
import android.net.VpnService
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.olcbox.app.vpn.service.OlcboxVpnActions

/** Explicit foreground user action. No scheduled or boot AWG activation. */
internal object AwgControlLab {
 const val START="org.olcbox.app.internal.AWG_START_360"
 const val START_RTC_LTE="org.olcbox.app.internal.RTC_LTE_START_360"
 enum class State { Off,Starting,Active,Held,Unavailable }
 private val mutable=MutableStateFlow(State.Off)
 private val rtcMutable=MutableStateFlow(State.Off)
 val rtcState=rtcMutable.asStateFlow()
 fun publishRtc(value:State){rtcMutable.value=value}
 fun correctPhysicalNetwork(context:Context,wifi:Boolean):Boolean{
  val cm=context.getSystemService(android.net.ConnectivityManager::class.java)?:return false
  val required=if(wifi)android.net.NetworkCapabilities.TRANSPORT_WIFI else android.net.NetworkCapabilities.TRANSPORT_CELLULAR
  return cm.allNetworks.any{net->cm.getNetworkCapabilities(net)?.let{caps->
    caps.hasTransport(required)&&caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET)&&
    caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)&&caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
   }==true}
 }
 val state=mutable.asStateFlow()
 fun publish(value:State){mutable.value=value}
 fun request(context:Context,action:String):Boolean{
  require(action==START||action==START_RTC_LTE)
  if(!correctPhysicalNetwork(context,action==START)||runCatching{VpnService.prepare(context)!=null}.getOrDefault(true))return false
  return runCatching{
   ContextCompat.startForegroundService(context.applicationContext,Intent().apply{
    setClassName(context.packageName,OlcboxVpnActions.SERVICE_CLASS_NAME);this.action=action
   });true
  }.getOrDefault(false)
 }
}
