#!/usr/bin/env python3
"""Tile and Settings network availability follow the existing service selector,
not 'any available network'. AWG requires validated Wi-Fi; explicit RTC over
cellular remains usable on a whitelisted carrier even without system validation.
The separately armed automatic LTE handoff's stronger validation is unchanged."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service"
p=root/"engine/AwgControlLab.kt"
s=p.read_text()
old='''  val required=if(wifi)android.net.NetworkCapabilities.TRANSPORT_WIFI else android.net.NetworkCapabilities.TRANSPORT_CELLULAR
  return cm.allNetworks.any{net->cm.getNetworkCapabilities(net)?.let{caps->
    caps.hasTransport(required)&&caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET)&&
    caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)&&caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
   }==true}'''
assert s.count(old)==1
s=s.replace(old,'''  val active=cm.activeNetwork
  val selected=org.olcbox.app.vpn.UpstreamNetworkSelector.selectBest(cm.allNetworks,null){net->
   val caps=cm.getNetworkCapabilities(net)?:return@selectBest -1
   if(caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)||
      !caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET))return@selectBest -1
   val t=when{
    caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)->org.olcbox.app.vpn.UpstreamTransport.Wifi
    caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR)->org.olcbox.app.vpn.UpstreamTransport.Cellular
    else->org.olcbox.app.vpn.UpstreamTransport.Other
   }
   org.olcbox.app.vpn.UpstreamNetworkSelector.priority(net==active,
     caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED),t)
  }?:return false
  val caps=cm.getNetworkCapabilities(selected)?:return false
  if(caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)||
      !caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET))return false
  return if(wifi)caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)&&
    caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)
  else caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR)''',1)
p.write_text(s)
p=root/"OlcboxVpnService.kt";s=p.read_text()
old="            val correctNetwork=network?.transportOrNull()==if(awgCommand)UpstreamTransport.Wifi else UpstreamTransport.Cellular"
assert s.count(old)==1
s=s.replace(old,'''            val expected=if(awgCommand)UpstreamTransport.Wifi else UpstreamTransport.Cellular
            val correctNetwork=network?.transportOrNull()==expected&&
                (!awgCommand||network?.let{connectivityManager.getNetworkCapabilities(it)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)}==true)''',1)
old="                if(findActiveUpstreamNetwork()?.transportOrNull()!=expected){"
assert s.count(old)==1
s=s.replace(old,'''                val selected=findActiveUpstreamNetwork()
                if(selected?.transportOrNull()!=expected||
                    (awgCommand&&selected?.let{connectivityManager.getNetworkCapabilities(it)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)}!=true)){''',1)
old="        if(upstream==null||upstream.transportOrNull()!=UpstreamTransport.Wifi){"
assert s.count(old)==1
s=s.replace(old,'''        if(upstream==null||upstream.transportOrNull()!=UpstreamTransport.Wifi||
            connectivityManager.getNetworkCapabilities(upstream)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)!=true){''',1)
s=s.replace('setStatus(VpnStatus.Error("AmneziaWG доступна по Wi-Fi"));updateNotification("Подключите Wi-Fi")','setStatus(VpnStatus.Error("Нужна рабочая сеть Wi-Fi"));updateNotification("Подключите Wi-Fi")',1)
p.write_text(s)
print("AWG_RC_SHARED_PHYSICAL_NETWORK_SELECTION_APPLIED")
