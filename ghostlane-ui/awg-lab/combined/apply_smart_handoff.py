#!/usr/bin/env python3
"""Preserve an already armed LTE-only automation preference, without new
automatic AWG starts or passive VPN consent claims."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn"
p=root/"service/OlcboxVpnService.kt"
s=p.read_text()
def edit(old,new):
 global s
 if s.count(old)!=1:raise SystemExit(f"unsafe smart anchor {s.count(old)}: {old[:120]}")
 s=s.replace(old,new,1)
edit("                SmartConnectionControl334.disarm(this@OlcboxVpnService)\n                awgRequestedLab=awgCommand",
    "                // Retain a previously explicit LTE-only preference; the Smart controller is fenced while AWG owns Wi-Fi.\n                awgRequestedLab=awgCommand")
edit('''        if(upstream==null||upstream.transportOrNull()!=UpstreamTransport.Wifi){
            control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)''','''        if(upstream==null||upstream.transportOrNull()!=UpstreamTransport.Wifi){
            val bundle=storedBundle()
            val rtcProfile=bundle.locations.firstOrNull{it.storageId==bundle.activeLocationId}?.location?.kind==org.olcbox.app.net.LocationKind.Olcrtc
            val cellular=upstream?.transportOrNull()==UpstreamTransport.Cellular
            val validated=upstream?.let{connectivityManager.getNetworkCapabilities(it)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)}==true
            if(org.olcbox.app.vpn.service.engine.AwgSmartHandoffPolicyLab.maySwitchToRtc(
                SmartConnectionControl334.enabled.value,SmartConnectionControl334.requested(),
                vpnInterface!=null&&isCallbackRegistered,requestedGeneration==generation&&awgRequestedLab,
                cellular,validated,rtcProfile)){
                // Previous AWG/HEV native stops are joined above. An existing
                // user-selected LTE automation permission, not an AWG failure,
                // owns this switch. Never reclaim permission from another VPN.
                awgRequestedLab=false;rtcLteRequestedLab=true
                youtubeRequested=YoutubeExperimentPrefs353.enabled(this)
                control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off)
                control.publishRtc(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting)
                addLog("Explicit LTE-only automation: AWG Wi-Fi retired; switching to RTC")
                startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                return
            }
            control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)''')
p.write_text(s)
q=root/"SmartConnectionService334.kt"
s=q.read_text()
old="        if (!running || !SmartConnectionControl334.enabled.value) return"
assert s.count(old)==1
q.write_text(s.replace(old,old+'''
        val awg=org.olcbox.app.vpn.service.engine.AwgControlLab.state.value
        if(awg!=org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off &&
            network==SmartPhysicalNetwork.Wifi){
            show("AmneziaWG по Wi-Fi · LTE ожидает")
            return
        }''',1))
print("AWG_ARMED_LTE_HANDOFF_APPLIED")
