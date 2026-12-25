package org.olcbox.app.vpn
fun main() {
    val wifi=DpiNetwork(DpiPhysical.Wifi,123L,true)
    val cellular=DpiNetwork(DpiPhysical.Cellular,234L,true)
    val base=DpiInputs(true,wifi,10234,false,false,false,false,true,false,true,false)
    check(YoutubeLocalPolicy.desired(base)==DpiTarget.WifiYoutubeOnly)
    check(YoutubeLocalPolicy.route(base,10234)==DpiFlow.LocalWifi)
    check(YoutubeLocalPolicy.route(base,10235)==DpiFlow.Baseline)
    check(YoutubeLocalPolicy.route(base,null)==DpiFlow.Hold)
    val fence=DpiStartFence()
    val first=fence.observe(wifi);check(fence.accept(first));check(!fence.accept(first))
    check(fence.observe(wifi)==first);check(!fence.mayStart(first))
    val mobile=fence.observe(cellular);check(!fence.stillValid(first));check(!fence.mayStart(mobile))
    val second=fence.observe(wifi);check(second!=first && fence.accept(second))
    fence.disarm();check(!fence.stillValid(second))
    // Exhaustive independent combinations incl. stale localReady and system-managed modes.
    var checks=0
    for(enabled in listOf(false,true))
    for(net in listOf(wifi,cellular,DpiNetwork(DpiPhysical.Unknown,null,false),DpiNetwork(DpiPhysical.Wifi,888L,false),DpiNetwork(DpiPhysical.Wifi,null,true)))
    for(foreign in listOf(false,true))
    for(alwaysOn in listOf(false,true))
    for(lockdown in listOf(false,true))
    for(requested in listOf(false,true))
    for(allowed in listOf(false,true))
    for(ready in listOf(false,true))
    for(localReady in listOf(false,true))
    for(failed in listOf(false,true)) {
        val i=base.copy(enabled=enabled,network=net,foreignVpn=foreign,systemAlwaysOn=alwaysOn,lockdown=lockdown,
            rtcRequested=requested,rtcAllowed=allowed,rtcReady=ready,localReady=localReady,localFailedForGeneration=failed)
        val route=YoutubeLocalPolicy.route(i,10234)
        if(!enabled) check(route==DpiFlow.Baseline)
        if(enabled && net.kind==DpiPhysical.Cellular) check(route==DpiFlow.Rtc||route==DpiFlow.Hold)
        if(route==DpiFlow.LocalWifi) check(enabled && net.kind==DpiPhysical.Wifi && net.validated &&
            net.handle!=null && !foreign && !alwaysOn && !lockdown && localReady && !failed)
        check(YoutubeLocalPolicy.route(i,10235)!=DpiFlow.LocalWifi)
        check(YoutubeLocalPolicy.route(i,null)!=DpiFlow.LocalWifi)
        checks++
    }
    println("YOUTUBE LOCAL POLICY PASS: $checks combinations, no local egress on LTE")
}
