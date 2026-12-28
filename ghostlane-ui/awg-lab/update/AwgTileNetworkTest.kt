package org.olcbox.app.vpn
fun main(){
 val wifi=UpstreamCandidate(true,true,UpstreamTransport.Wifi)
 val lte=UpstreamCandidate(false,true,UpstreamTransport.Cellular)
 check(listOf(wifi,lte)[UpstreamNetworkSelector.selectIndex(listOf(wifi,lte))!!].transport==UpstreamTransport.Wifi)
 val wifiParked=wifi.copy(isActive=false);val lteActive=lte.copy(isActive=true)
 check(listOf(wifiParked,lteActive)[UpstreamNetworkSelector.selectIndex(listOf(wifiParked,lteActive))!!].transport==UpstreamTransport.Cellular)
 // A usable active whitelisted cellular route need not be system-validated
 // for deliberate olcRTC; automatic handoff uses a separate strict matrix.
 val limited=lteActive.copy(isValidated=false)
 check(UpstreamNetworkSelector.priority(limited.isActive,limited.isValidated,limited.transport)>
  UpstreamNetworkSelector.priority(wifiParked.isActive,wifiParked.isValidated,wifiParked.transport))
 println("AWG_RC_DUAL_NETWORK_SELECTION_MATRIX_PASS")
}
