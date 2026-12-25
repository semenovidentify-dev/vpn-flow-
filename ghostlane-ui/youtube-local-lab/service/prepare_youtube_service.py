#!/usr/bin/env python3
"""Materialize experimental service wiring against exact effective 35.6.352.
No APK launch or user setting changes. Source-only lab until composed build passes.
"""
import hashlib,sys,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(root,name,sha):
    p=root/name; d=p.read_bytes()
    assert hashlib.sha256(d).hexdigest()==sha,(name,"not exact effective base")
    return d.decode()
def change(s,a,b):
    assert s.count(a)==1,(a[:100],s.count(a))
    return s.replace(a,b,1)
def service(s):
    def one(a,b):
        nonlocal s
        s=change(s,a,b)
    one('import org.olcbox.app.vpn.SmartConnectionControl334','''import org.olcbox.app.vpn.SmartConnectionControl334
import org.olcbox.app.vpn.YoutubeExperimentPrefs353
import org.olcbox.app.vpn.YoutubeRuntime353
import org.olcbox.app.vpn.YoutubeTransition353
import org.olcbox.app.vpn.YoutubeHevRoute353
import org.olcbox.app.vpn.YoutubeLocalPolicy
import org.olcbox.app.vpn.DpiTarget
import org.olcbox.app.vpn.DpiPhysical''')
    one('    private var tunSpec: TunSpec? = null','''    @Volatile private var youtubeRequested = false
    @Volatile private var youtubeRuntime: YoutubeRuntime353? = null
    @Volatile private var youtubeTicket: YoutubeTransition353.Ticket? = null
    @Volatile private var youtubeLocalOnly = false
    private var tunSpec: TunSpec? = null''')
    one('            if (network != currentNetwork) return\n\n            networkLossJob?.cancel()', '''            if (network != currentNetwork) return
            youtubeRuntime?.let { runtime ->
                runtime.revoke(network)
                val stoppedGeneration=runtime.transitions.read().generation
                scope.launch {
                    tunnelMutex.withLock {
                        if(youtubeRuntime===runtime && runtime.transitions.read().generation==stoppedGeneration){
                            stopBridge()
                            runtime.stop()
                        }
                    }
                }
            }

            networkLossJob?.cancel()''')
    one('        private fun applySelectedUpstream(upstream: Network, reason: String) {\n            if (currentNetwork == upstream) {','''        private fun applySelectedUpstream(upstream: Network, reason: String) {
            val experimental=youtubeRuntime
            if(youtubeRequested && experimental!=null &&
                (currentNetwork!=upstream || (youtubeTicket!=null &&
                    experimental.transitions.read().network!=experimental.physicalNetwork(upstream)))) {
                experimental.transitions.fence()
                updateUnderlyingNetwork(upstream)
                startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                return
            }
            if (currentNetwork == upstream) {''')
    one('                addLog("Smart connection: parking on Wi-Fi")','''                if(YoutubeExperimentPrefs353.enabled(this) && youtubeRequested) {
                    SmartConnectionControl334.parkFinished()
                    if(youtubeRuntime==null || !youtubeLocalOnly)
                        startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                    return START_NOT_STICKY
                }
                addLog("Smart connection: parking on Wi-Fi")''')
    one('        val isRestart = shouldRestartForStartCommand()','''        youtubeRequested = YoutubeExperimentPrefs353.enabled(this) && !bySystem &&
            !(Build.VERSION.SDK_INT>=29 && runCatching { isAlwaysOn || isLockdownEnabled }.getOrDefault(true))
        val isRestart = shouldRestartForStartCommand()''')
    one('        val previousStartupJob = startupJob','''        // Old routed HEV runs may still be alive while the next run is queued.
        // They are fenced immediately, even before acquiring the service lock.
        youtubeRuntime?.transitions?.fence()
        val previousStartupJob = startupJob''')
    one('        refreshWakeLock(force = true)\n\n        startupJob = scope.launch {','''        if(!youtubeRequested || !SmartConnectionControl334.enabled.value ||
            findActiveUpstreamNetwork()?.transportOrNull()!=UpstreamTransport.Wifi)
            refreshWakeLock(force = true)

        startupJob = scope.launch {''')
    one('                    val tunMode = connectionMode == AndroidConnectionMode.Tun','''                    if(prepareYoutubeSession(requestedGeneration))return@withLock
                    coroutineContext.ensureActive()
                    if(requestedGeneration!=generation)return@withLock
                    val tunMode = connectionMode == AndroidConnectionMode.Tun''')
    one('                            verified = sessionVerified,\n                            startedBySystem = startedBySystem','''                            verified = sessionVerified || youtubeRuntime!=null,
                            startedBySystem = startedBySystem''')
    one('            verified = sessionVerified,\n            startedBySystem = startedBySystem\n        )\n        if (held)', '''            verified = sessionVerified || youtubeRuntime!=null,
            startedBySystem = startedBySystem
        )
        if (held)''')
    one('                            restartBridge = forceFullRestart,','                            restartBridge = forceFullRestart || youtubeRuntime!=null,')
    # Prepare the app-only or full captured TUN before any transport attempts.
    one('    private inline fun <T> phaseTime(phase: String, block: () -> T): T {','''    /**
     * Only called inside tunnelMutex, before the baseline location/transport
     * path. A true result means an app-only Wi-Fi or held experimental TUN was
     * handled here. A false result continues the existing RTC reconnect path.
     * Disabled: no controller, file read, native load, callback or extra job.
     */
    private suspend fun prepareYoutubeSession(requestedGeneration:Long):Boolean {
        var runtime=youtubeRuntime
        if(!youtubeRequested){
            if(runtime!=null){
                if(!stopBridge())return true
                runtime.stop()
                youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false
            }
            return false
        }
        if(runtime==null){
            runtime=YoutubeRuntime353(this){ _ ->
                val r=youtubeRuntime
                val ticket=youtubeTicket
                if(r!=null && ticket!=null && r.transitions.localFailure(ticket)){
                    startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                }
            }
            youtubeRuntime=runtime
        }
        if(!stopBridge()){
            setStatus(VpnStatus.Reconnecting);updateNotification("Waiting for tunnel")
            return true
        }
        runtime.stop()
        val uid=runtime.classifier.resolveInstalledUid()
        if(uid==null){
            // Cannot distinguish a shared UID or an unavailable official app.
            // Never enable a local route for an unproven owner.
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeRequested=false
            return false
        }
        val upstream=currentNetwork
        val physical=runtime.physicalNetwork(upstream)
        val managed=startedBySystem || (Build.VERSION.SDK_INT>=29 &&
            runCatching { isAlwaysOn || isLockdownEnabled }.getOrDefault(true))
        if(managed){
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeRequested=false
            return false
        }
        youtubeLocalOnly=SmartConnectionControl334.enabled.value && physical.kind==DpiPhysical.Wifi
        val ticket=runtime.transitions.begin(physical,uid,!youtubeLocalOnly,!youtubeLocalOnly,false,false,false)
        youtubeTicket=ticket
        setStatus(VpnStatus.Reconnecting)
        val spec=currentTunSpec()
        // Hold the original descriptor during seamless TUN handover, including
        // Wi-Fi app-only -> cellular full tunnel. No close-before-establish.
        if(vpnInterface==null){
            when(val established=establishSystemVpnTunnel(spec)){
                is Established.Up -> if(!adoptInterface(established.pfd,spec,requestedGeneration))return true
                is Established.BadLists -> {updateNotification(established.message);return true}
                is Established.Refused -> {updateNotification(established.message);return true}
            }
        }else if(TunnelSession.needsHandover(tunSpec,spec)){
            val failure=handOverInterface(requestedGeneration)
            if(failure!=null){updateNotification(failure);return true}
        }
        coroutineContext.ensureActive()
        if(requestedGeneration!=generation || !isCallbackRegistered)return true
        val target=runtime.transitions.target(ticket)
        if(target==DpiTarget.WifiYoutubeOnly || target==DpiTarget.WifiWithRtc){
            if(upstream==null || !runtime.startLocal(ticket,upstream)){
                runtime.transitions.localFailure(ticket)
            }
        }
        if(youtubeLocalOnly){
            stopMobileAndWait()
            coroutineContext.ensureActive()
            if(requestedGeneration!=generation)return true
            val endpoint=runtime.endpoint(ticket)
            val pfd=vpnInterface
            if(endpoint==null || pfd==null || !runtime.transitions.ready(ticket,true,true,false)){
                updateNotification("YouTube: waiting for Wi-Fi")
                runtime.stop()
                return true
            }
            if(!startTun2socks(pfd,reportError=false)){
                runtime.transitions.localFailure(ticket);runtime.stop()
                updateNotification("YouTube: waiting for safe connection")
                return true
            }
            // Local-only is not an authenticated RTC session. Do not start its
            // watchdog, lazy subscription probe, channel proxy or wake lock.
            OlcboxVpnState.channelProxy=null
            OlcboxVpnState.channelProbe?.close();OlcboxVpnState.channelProbe=null
            OlcboxVpnState.setStatus(VpnStatus.Connected,null)
            publishSystemVpnMode(VpnStatus.Connected)
            updateNotification("YouTube: local Wi-Fi")
            return true
        }
        val login=runtime.rtcCredentials()
        socksUsername=login.first;socksPassword=login.second
        return false
    }

    private fun youtubeRtcReady(ready:Boolean,eligible:Boolean):Boolean {
        val runtime=youtubeRuntime?:return ready
        val ticket=youtubeTicket?:return false
        if(!ready)return false
        return runtime.transitions.ready(ticket,false,runtime.endpoint(ticket)!=null,
            eligible && activeCorePort==null)
    }

    private inline fun <T> phaseTime(phase: String, block: () -> T): T {''')
    # Important: eligible must be the same RTC-only planner used for MTS/KTalk.
    one('                return if (engine.start(location, upstream, requestedGeneration, setErrorOnFailure))\n                    TransportAdmission() else null','''                return if (youtubeRtcReady(engine.start(location, upstream, requestedGeneration, setErrorOnFailure),false))
                    TransportAdmission() else null''')
    one('            return if (ready) TransportAdmission(verifiedExit) else null','            return if (youtubeRtcReady(ready,true)) TransportAdmission(verifiedExit) else null')
    # Preserve 343 AUTO admission/344 startup timing. Early verification is
    # allowed only for a captured experimental TUN deliberately held before HEV.
    one('    private suspend fun verifyTunnel(): TunnelExit? {','    private suspend fun verifyTunnel(allowExperimentalHold:Boolean=false): TunnelExit? {')
    one('        fun pathStillCurrent() = upstream != null && upstream == currentNetwork &&\n            (!verifyingTun || (bridge != null && bridge === tun2socksThread && canReconnectTransportInPlace()))', '''        val heldRuntime=youtubeRuntime
        val heldTicket=youtubeTicket
        fun pathStillCurrent() = upstream != null && upstream == currentNetwork &&
            (!verifyingTun || (bridge != null && bridge === tun2socksThread && canReconnectTransportInPlace()) ||
                (allowExperimentalHold && heldRuntime!=null && heldTicket!=null && vpnInterface!=null &&
                    heldRuntime===youtubeRuntime && heldRuntime.transitions.read().generation==heldTicket.generation))''')
    one('                    val exit = verifyTunnel()\n                    coroutineContext.ensureActive()','                    val exit = verifyTunnel(allowExperimentalHold=true)\n                    coroutineContext.ensureActive()')
    # The configured local base target is used only by the per-generation routed bridge.
    one('        val file = File(filesDir, TUN2SOCKS_CONFIG_FILE_NAME)\n        file.writeText(','''        val file = File(filesDir, TUN2SOCKS_CONFIG_FILE_NAME)
        val local=if(youtubeLocalOnly)youtubeTicket?.let{youtubeRuntime?.endpoint(it)} else null
        if(youtubeLocalOnly && local==null)error("No current local endpoint")
        file.writeText(''')
    one('                socksAddress = socksConnectHost(),\n                socksPort = socksListenPort,\n                corePort = activeCorePort,\n                username = upstreamLogin().first,\n                password = upstreamLogin().second,','''                socksAddress = if(local!=null)"127.0.0.1" else socksConnectHost(),
                socksPort = local?.port ?: socksListenPort,
                corePort = if(local!=null)null else activeCorePort,
                username = local?.username ?: upstreamLogin().first,
                password = local?.password ?: upstreamLogin().second,''')
    one('                udp = engine.hevUdpLane()','                udp = if(local!=null)"udp" else engine.hevUdpLane()')
    one('    private fun currentBridgeTarget(): BridgeTarget {\n        val (username, password) = upstreamLogin()','''    private fun currentBridgeTarget(): BridgeTarget {
        if(youtubeLocalOnly){
            val endpoint=youtubeTicket?.let{youtubeRuntime?.endpoint(it)}
            if(endpoint!=null)return BridgeTarget("127.0.0.1",endpoint.port,endpoint.username,endpoint.password)
        }
        val (username, password) = upstreamLogin()''')
    # Capture a single immutable local+RTC endpoint with an immutable HEV ticket.
    one('            val nativeFd = ParcelFileDescriptor.dup(pfd.fileDescriptor).detachFd()\n            val configFile = writeTun2socksConfig()','''            val runtime=youtubeRuntime
            val ticket=youtubeTicket
            if(runtime!=null && ticket==null)return false
            val state=runtime?.transitions?.read()
            if(runtime!=null && (state?.generation!=ticket?.generation || state?.pending==true))return false
            val local=ticket?.let{runtime?.endpoint(it)}
            val login=upstreamLogin()
            val force=runtime!=null && state?.rtcReady==true &&
                login.first.startsWith("obd-ytrtc-v1-") && activeCorePort==null
            val routedClassifier=if(runtime!=null && ticket!=null)
                YoutubeHevRoute353.Classifier(runtime.classifier,runtime.transitions,ticket.generation,
                    youtubeLocalOnly,force) else null
            val configFile = writeTun2socksConfig()
            val nativeFd = ParcelFileDescriptor.dup(pfd.fileDescriptor).detachFd()''')
    one('                    val result = startTun2socksNative(configFile.absolutePath, nativeFd)','''                    val result = if(routedClassifier!=null)
                        YoutubeHevRoute353().nativeRun(configFile.absolutePath,nativeFd,local?.port?:0,
                            local?.username,local?.password,if(force)login.first+"-force" else null,
                            if(force)login.second else null,routedClassifier)
                    else startTun2socksNative(configFile.absolutePath, nativeFd)''')
    one('    private fun currentTunSpec(): TunSpec =\n        TunSpec(splitTunnelMode.value, splitTunnelProxyApps.toSet(), splitTunnelBypassApps.toSet())','''    private fun currentTunSpec(): TunSpec {
        val yt=YoutubeLocalPolicy.YOUTUBE_PACKAGE
        if(youtubeRuntime==null)
            return TunSpec(splitTunnelMode.value,splitTunnelProxyApps.toSet(),splitTunnelBypassApps.toSet())
        if(youtubeLocalOnly)
            return TunSpec(AndroidSplitTunnelMode.ProxySelected.value,setOf(yt),emptySet())
        // Keep the user's other app selections. The opted-in official YouTube
        // app must be captured on cellular even if previously excluded.
        return TunSpec(splitTunnelMode.value,
            if(splitTunnelMode==AndroidSplitTunnelMode.ProxySelected)splitTunnelProxyApps.toSet()+yt else splitTunnelProxyApps.toSet(),
            if(splitTunnelMode==AndroidSplitTunnelMode.BypassSelected)splitTunnelBypassApps.toSet()-yt else splitTunnelBypassApps.toSet())
    }''')
    one('    private fun cleanup(stopService: Boolean = true) {\n        if (cleanupJob?.isActive == true) return','''    private fun cleanup(stopService: Boolean = true) {
        youtubeRuntime?.transitions?.fence()
        if (cleanupJob?.isActive == true) return''')
    one('        cleanupJob = scope.launch {\n            try {\n                stopVisibleVpnProcesses()','''        cleanupJob = scope.launch {
            try {
                youtubeRuntime?.stop()
                youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false
                stopVisibleVpnProcesses()''')
    return s
def smart(s):
    def one(a,b):
        nonlocal s
        s=change(s,a,b)
    one('        val currentNetwork = SmartNetworkObserver334.currentSnapshot(context).selected()\n        return SmartHandoff340.canAutoStart','''        val currentNetwork = SmartNetworkObserver334.currentSnapshot(context).selected()
        if(YoutubeExperimentPrefs353.enabled(context) && currentNetwork==SmartPhysicalNetwork.Wifi)
            return !otherVpnVisible340(context)
        return SmartHandoff340.canAutoStart''')
    one('        val step = SmartConnection334.decide(true, false, network, state,\n            true, gate.mayStart() && !startAccepted)','''        val experimentalWifi=network==SmartPhysicalNetwork.Wifi && YoutubeExperimentPrefs353.enabled(this)
        val step = if(experimentalWifi){
            if(idle && gate.mayStart() && !startAccepted)SmartDecision.Start else SmartDecision.Nothing
        }else SmartConnection334.decide(true, false, network, state,
            true, gate.mayStart() && !startAccepted)''')
    return s
def main(root,out):
    orig=read(root,'OlcboxVpnService.kt','0450c1905818e1fc016e8108f3e5685cb4f6c5edffc2a0f7141e6a366d61d6a5')
    smart_orig=read(root,'SmartConnectionService334.kt','88554e55c4a6d254be67dcc288059eb0fdde8c270b581fe56bda7ddceeb68110')
    manifest=read(root,'AndroidManifest.xml','4a1595800af393cd8b0a31448675621fc477fa6c8f5e3e31f70375220600db4c')
    outputs={'OlcboxVpnService.kt':service(orig),'SmartConnectionService334.kt':smart(smart_orig),
      'AndroidManifest.xml':change(manifest,'    <queries>','    <queries>\n        <package android:name="com.google.android.youtube" />')}
    assert not out.exists()
    out.mkdir(parents=True)
    for name,value in outputs.items():(out/name).write_text(value)
    print("EXACT 352 SOURCE OVERLAY MATERIALIZED; NOT A BUILT APK")
if __name__=="__main__":
    assert len(sys.argv)==3 and not sys.flags.optimize
    main(Path(sys.argv[1]),Path(sys.argv[2]))
