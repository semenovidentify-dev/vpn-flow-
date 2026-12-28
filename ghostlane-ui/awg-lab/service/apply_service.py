#!/usr/bin/env python3
"""Wire the separate AWG engine into the exact Android service ownership path.
This patch deliberately does not enable local direct YouTube alongside AWG yet.
No public APK until complete end-to-end admission and switch proof."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])
a=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service"
p=a/"OlcboxVpnService.kt"
s=p.read_text()
def edit(old,new):
 global s
 if s.count(old)!=1: raise SystemExit(f"unsafe anchor {s.count(old)}: {old[:120]}")
 s=s.replace(old,new,1)
edit("private val engine = RustEngineSession(engineHost)",'''private val engine = RustEngineSession(engineHost)
    private val awgLab=org.olcbox.app.vpn.service.engine.AwgLabRoutingSession(engineHost)
    @Volatile private var awgRequestedLab=false
    @Volatile private var awgOwnerLab=false
    @Volatile private var rtcLteRequestedLab=false''')
edit("        when (startIntent.action) {",'''        val awgCommand=startIntent.action==org.olcbox.app.vpn.service.engine.AwgControlLab.START
        val rtcLteCommand=startIntent.action==org.olcbox.app.vpn.service.engine.AwgControlLab.START_RTC_LTE
        if(awgCommand||rtcLteCommand){
            val network=findActiveUpstreamNetwork()
            val correctNetwork=network?.transportOrNull()==if(awgCommand)UpstreamTransport.Wifi else UpstreamTransport.Cellular
            val managed=startedBySystem || (Build.VERSION.SDK_INT>=29 && runCatching {isAlwaysOn||isLockdownEnabled}.getOrDefault(true))
            val consent=runCatching {android.net.VpnService.prepare(this)==null}.getOrDefault(false)
            if(!correctNetwork||managed||!consent||(flags and START_FLAG_REDELIVERY)!=0){
                addLog("Explicit transport start rejected: network, ownership or consent")
                if(!shouldRestartForStartCommand())stopSelf(startId)
                return START_NOT_STICKY
            }
        }
        when (startIntent.action) {
            org.olcbox.app.vpn.service.engine.AwgControlLab.START,
            org.olcbox.app.vpn.service.engine.AwgControlLab.START_RTC_LTE -> Unit''')
edit("            SmartConnectionControl334.ACTION_PARK -> {",'''            SmartConnectionControl334.ACTION_PARK -> {
                if(awgRequestedLab){SmartConnectionControl334.parkFinished();return START_NOT_STICKY}''')
edit("            OlcboxVpnActions.ACTION_START_VPN -> {",'''            OlcboxVpnActions.ACTION_START_VPN -> {
                if(awgRequestedLab && startIntent.getBooleanExtra(SmartConnectionControl334.EXTRA_AUTO_START_340,false)){
                    addLog("Automatic RTC start suppressed during explicitly selected AWG")
                    return START_NOT_STICKY
                }''')
edit("                        loadStartOptions(startIntent) to YoutubeExperimentPrefs353.enabled(this@OlcboxVpnService)",'''                        if(awgCommand && org.olcbox.app.vpn.service.engine.AwgLabBackendAccess.backend?.hasProfile(this@OlcboxVpnService)!=true)
                            error("AWG profile unavailable")
                        if(rtcLteCommand){
                            val bundle=storedBundle()
                            if(bundle.locations.firstOrNull{it.storageId==bundle.activeLocationId}?.location?.kind!=org.olcbox.app.net.LocationKind.Olcrtc)error("RTC location unavailable")
                        }
                        loadStartOptions(startIntent) to YoutubeExperimentPrefs353.enabled(this@OlcboxVpnService)''')
edit("            val baseline=if(bySystem)options.copy(connectionMode=AndroidConnectionMode.Tun) else options",'''            val baseline=if(bySystem||awgCommand||rtcLteCommand)options.copy(connectionMode=AndroidConnectionMode.Tun) else options
            if(awgCommand||rtcLteCommand){
                val expected=if(awgCommand)UpstreamTransport.Wifi else UpstreamTransport.Cellular
                if(findActiveUpstreamNetwork()?.transportOrNull()!=expected){
                    addLog("Explicit transport start superseded by network change")
                    if(!shouldRestartForStartCommand())stopSelf(startId)
                    return@launch
                }
                SmartConnectionControl334.disarm(this@OlcboxVpnService)
                awgRequestedLab=awgCommand
                rtcLteRequestedLab=rtcLteCommand
                org.olcbox.app.vpn.service.engine.AwgControlLab.publishRtc(if(rtcLteCommand)org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting else org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off)
                youtubeOnlyRequested=false
                org.olcbox.app.vpn.service.engine.AwgControlLab.publish(
                    if(awgCommand)org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting
                    else org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off)
            }
            if(bySystem){awgRequestedLab=false;rtcLteRequestedLab=false}''')
edit("youtubeRequested = experimentStillEnabled && !bySystem &&","youtubeRequested = experimentStillEnabled && !bySystem && !awgRequestedLab &&")
edit("        return START_REDELIVER_INTENT\n    }","        return if(awgCommand||rtcLteCommand)START_NOT_STICKY else START_REDELIVER_INTENT\n    }")
edit("                    if(prepareYoutubeSession(requestedGeneration))return@withLock",'''                    if(awgRequestedLab){
                        startAwgLab(requestedGeneration)
                        return@withLock
                    }
                    if(awgOwnerLab){
                        if(!stopBridge()){waitAndRetry361(requestedGeneration,"Waiting for tunnel","previous AWG bridge pending");return@withLock}
                        stopMobileAndWait()
                    }
                    if(rtcLteRequestedLab&&findActiveUpstreamNetwork()?.transportOrNull()!=UpstreamTransport.Cellular){
                        stopBridgeForHold();stopMobileAndWait()
                        setStatus(VpnStatus.Error("Подключите LTE"));updateNotification("Подключите LTE")
                        return@withLock
                    }
                    if(prepareYoutubeSession(requestedGeneration))return@withLock''')
edit("    private suspend fun startFullTunnel(",'''    private suspend fun startAwgLab(requestedGeneration:Long){
        val control=org.olcbox.app.vpn.service.engine.AwgControlLab
        control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting)
        setStatus(VpnStatus.Connecting)
        updateNotification("Подключаем AmneziaWG…")
        // Stop previous local engine and bridge before opening new native sockets.
        youtubeRequested=false
        if(prepareYoutubeSession(requestedGeneration))return
        YoutubeExperimentControl353.mode(YoutubeExperimentPrefs353.enabled(this),YoutubeExperimentControl353.Mode.Held)
        if(!stopBridge()){
            setStatus(VpnStatus.Reconnecting);control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)
            updateNotification("Ожидание остановки предыдущего подключения")
            return
        }
        stopMobileAndWait()
        coroutineContext.ensureActive()
        if(requestedGeneration!=generation || !awgRequestedLab)return
        val upstream=findActiveUpstreamNetwork()
        if(upstream==null||upstream.transportOrNull()!=UpstreamTransport.Wifi){
            control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)
            setStatus(VpnStatus.Error("AmneziaWG доступна по Wi-Fi"));updateNotification("Подключите Wi-Fi")
            return
        }
        updateUnderlyingNetwork(upstream)
        // Shared user app lists are applied by the original TUN builder.
        // Server-subscription overrides are not silently applied to a different VPN.
        val configured=storedBundle().routing
        if(configured.mode !in listOf(RoutingMode.Global,RoutingMode.BypassRussia,RoutingMode.BlockedOnly)){
            control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)
            setStatus(VpnStatus.Error("Режим маршрутизации не поддержан"));return
        }
        routingSettings=configured
        routingMode=configured.mode
        providerRoutingLog=null
        verboseDebugLogs=configured.verboseDebugLogs
        OlcboxVpnState.activeLocation=null
        awgOwnerLab=true
        fun current()=requestedGeneration==generation&&awgRequestedLab&&currentNetwork==upstream&&
            networkLossFence.snapshot(requestedGeneration)?.network!=upstream
        suspend fun failure(){
            if(!current())return
            stopBridgeForHold();stopMobileAndWait()
            if(requestedGeneration!=generation)return
            control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)
            setStatus(VpnStatus.Error("Не удалось подключить AmneziaWG"))
            updateNotification("AmneziaWG: подключение не подтверждено")
        }
        if(!awgLab.start(upstream,requestedGeneration,::current){engine.refilterDir(it)}){
            failure();return
        }
        coroutineContext.ensureActive()
        if(!current())return
        val spec=currentTunSpec()
        if(vpnInterface==null){
            when(val established=establishSystemVpnTunnel(spec)){
                is Established.Up->if(!adoptInterface(established.pfd,spec,requestedGeneration)){failure();return}
                else->{failure();return}
            }
        }else if(TunnelSession.needsHandover(tunSpec,spec)&&handOverInterface(requestedGeneration)!=null){
            failure();return
        }
        if(!awgLab.proveRemotePayload(::current)){failure();return}
        if(!ensureBridge()){failure();return}
        val identity=captureAdmissionIdentity(upstream,requestedGeneration)
        val exit=verifyTunnel(identity)
        // Separate authenticated AWG admission probe proved actual remote payload;
        // verify the shared routing front and current bridge as well.
        if(exit==null||awgLab.receivedBytes()<=0L||!isAdmissionIdentityCurrent(identity)){failure();return}
        if(!current())return
        control.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active)
        setStatus(VpnStatus.Connected)
        resetRecoveryState()
        updateNotification("AmneziaWG подключена")
        addLog("AWG authenticated path and received traffic verified")
        startWatchdog()
    }

    private suspend fun startFullTunnel(''')
edit("if (engine.networkChanged()) {","if (!awgOwnerLab && engine.networkChanged()) {")
edit('udp = if(local!=null)"udp" else engine.hevUdpLane()','udp = if(local!=null)"udp" else if(awgOwnerLab)"tcp" else engine.hevUdpLane()')
edit("private fun isActiveTransportRunning(): Boolean = engine.isTransportRunning()","private fun isActiveTransportRunning(): Boolean = if(awgOwnerLab)awgLab.isRunning() else engine.isTransportRunning()")
edit('if (activeCorePort != null) "core transport" else "olcRTC"','if(awgOwnerLab)"AmneziaWG" else if (activeCorePort != null) "core transport" else "olcRTC"')
edit("if (status is VpnStatus.Connected) engine.connected()",'''if (status is VpnStatus.Connected && !awgOwnerLab) engine.connected()
        val r=org.olcbox.app.vpn.service.engine.AwgControlLab
        // Explicit startup publishes Active only after the remote proof.
        // Invalidate that state immediately when the transport loses proof.
        if(awgRequestedLab){
            when(status){
                is VpnStatus.Connecting -> r.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting)
                is VpnStatus.Reconnecting, is VpnStatus.Error -> r.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held)
                else -> Unit
            }
        }
        val rtcActive=!awgRequestedLab&&currentNetworkTransport==UpstreamTransport.Cellular&&
            OlcboxVpnState.activeLocation?.kind==org.olcbox.app.net.LocationKind.Olcrtc
        r.publishRtc(when{
            status is VpnStatus.Connected&&rtcActive->org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active
            rtcLteRequestedLab&&(status is VpnStatus.Connecting||status is VpnStatus.Reconnecting)->org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting
            rtcLteRequestedLab&&vpnInterface!=null->org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held
            else->org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off
        })''')
edit("private fun connectedNotificationText(): String = \"${activeModeLabel()} Connected\"","private fun connectedNotificationText(): String = if(awgOwnerLab)\"AmneziaWG подключена\" else \"${activeModeLabel()} Connected\"")
edit("        engine.stop()\n    }",'''        if(awgOwnerLab){awgLab.stop();awgOwnerLab=false}else engine.stop()
    }''')
edit("        val socksPort = socksListenPort\n        stopMobile()","        val socksPort = activeCorePort ?: socksListenPort\n        stopMobile()")
edit("        startOptionsJob=null\n        cancelYoutubeUpdate364()",'''        startOptionsJob=null
        awgRequestedLab=false
        rtcLteRequestedLab=false
        org.olcbox.app.vpn.service.engine.AwgControlLab.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off)
        cancelYoutubeUpdate364()''')
# Owner-bound YT enable added by separate verified stage3 patch.
edit('''            !YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366)->"service retired"''','''            awgRequestedLab->"AWG active; YouTube local route not enabled in lab"
            !YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366)->"service retired"''')
p.write_text(s)
q=a/"engine/RustEngineSession.kt";s=q.read_text()
old="private suspend fun refilterDir(backend: RustCoreBackend)"
assert s.count(old)==1
q.write_text(s.replace(old,"internal suspend fun refilterDir(backend: RustCoreBackend)",1))
print("AWG_EXPLICIT_SERVICE_LIFECYCLE_APPLIED")
