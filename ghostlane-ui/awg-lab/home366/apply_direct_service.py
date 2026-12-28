#!/usr/bin/env python3
"""Qualified direct native AWG, official TUN FD path; routed fallback for rules/YT."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service"
p=root/"OlcboxVpnService.kt";s=p.read_text()
def edit(old,new):
 global s
 assert s.count(old)==1,(old[:130],s.count(old))
 s=s.replace(old,new,1)
edit("@Volatile private var awgOwnerLab=false","@Volatile private var awgOwnerLab=false\n    @Volatile private var directTunInterface366=false\n    @Volatile private var directVpnNetwork366:Network?=null")
edit("                    if(rtcLteRequestedLab&&findActiveUpstreamNetwork()",'''                    if(directTunInterface366){
                        // No HEV reader may ever be started on the old AWG-addressed FD.
                        if(!stopBridge()){waitAndRetry361(requestedGeneration,"Waiting for tunnel","previous bridge pending");return@withLock}
                        stopMobileAndWait()
                        if(vpnInterface!=null&&handOverInterface(requestedGeneration)!=null){
                            setStatus(VpnStatus.Reconnecting);return@withLock
                        }
                    }
                    if(rtcLteRequestedLab&&findActiveUpstreamNetwork()''')
edit("        if(!awgLab.start(upstream,requestedGeneration,::current){engine.refilterDir(it)}){",'''        val policyReason367=org.olcbox.app.vpn.service.engine.AwgDirectPolicy366.reason(
            Build.VERSION.SDK_INT,configured.mode==RoutingMode.Global,configured.needsRules,
            YoutubeExperimentPrefs353.enabled(this),configured.killSwitch)
        if(policyReason367!=null){
            addLog("AWG native direct declined: $policyReason367")
        }else{
            // No secret profile data or parser exception text is ever logged.
            val result=try{awgLab.prepareDirect(upstream,::current)}
                catch(e:CancellationException){throw e}
                catch(_:Exception){org.olcbox.app.vpn.service.engine.AwgDirectPreparation367(null,"profile_prepare_failed")}
            if(!current())return
            val directProfile=result.profile
            if(directProfile==null){addLog("AWG native direct declined: ${result.reason ?: "profile_unavailable"}")}
            else{
                addLog("AWG native direct attempting: ${if(directProfile.ipv6)"dual_stack" else "ipv4_only"}")
                if(startAwgDirect366(directProfile,upstream,requestedGeneration,::current))return
                if(!current())return
                // One direct attempt per generation. Close/join it before a routed fallback.
                awgLab.stop()
                directVpnNetwork366=null
                if(directTunInterface366&&vpnInterface!=null&&handOverInterface(requestedGeneration)!=null){failure();return}
                addLog("AWG native direct path not admitted; using verified routed fallback")
            }
        }
        // The previous profile's native TUN may still hold while policies change.
        if(directTunInterface366&&vpnInterface!=null&&handOverInterface(requestedGeneration)!=null){failure();return}
        if(!awgLab.start(upstream,requestedGeneration,::current){engine.refilterDir(it)}){''')
edit("        addLog(\"AWG authenticated path and received traffic verified\")","        addLog(\"AWG routed path: HEV and authenticated routing front verified\")")
edit("    private suspend fun startFullTunnel(",'''    /** One native direct device, raw duplicated Android FD. Internal control UID
     * is captured so the authenticated remote proof and update client use the owned VPN.
     * User-selected application lists themselves are unchanged. */
    private suspend fun startAwgDirect366(prepared:org.olcbox.app.vpn.service.engine.AwgDirectPrepared366,
        upstream:Network,expectedGeneration:Long,current:()->Boolean):Boolean {
        fun reject(reason:String):Boolean{if(current())addLog("AWG native direct declined: $reason");return false}
        if(!current()||Build.VERSION.SDK_INT<29)return false
        val old=vpnInterface
        val spec=currentTunSpec()
        val pfd=try{
            val builder=Builder().setSession("Obhodus AWG").setMtu(prepared.mtu)
                 .addRoute("0.0.0.0",0).setBlocking(true)
            if(prepared.ipv6)builder.addRoute("::",0)
            prepared.addresses.forEach{builder.addAddress(it.address,it.prefix)}
            prepared.dns.forEach{builder.addDnsServer(it)}
            if(!applyDirectAppLists366(builder,spec))return reject("app_list_unavailable")
            builder.setUnderlyingNetworks(arrayOf(upstream))
            builder.establish()?:return reject("android_tun_unavailable")
        }catch(_:Exception){return reject("android_tun_configuration")}
        if(!adoptInterface(pfd,spec,expectedGeneration))return reject("tun_owner_retired")
        directTunInterface366=true
        OlcboxVpnState.awgDirectPending366=true
        old?.let{runCatching{it.close()}}
        if(!current())return false
        unbindProcessFromNetwork()
        if(!awgLab.startDirect(prepared,upstream,pfd,current))return reject("native_start_failed")
        val deadline=android.os.SystemClock.elapsedRealtime()+3_000L
        var owned:Network?=null
        while(current()&&android.os.SystemClock.elapsedRealtime()<deadline){
            val network=connectivityManager.activeNetwork
            val caps=network?.let{connectivityManager.getNetworkCapabilities(it)}
            if(network!=null&&caps?.hasTransport(NetworkCapabilities.TRANSPORT_VPN)==true&&
                caps.ownerUid==android.os.Process.myUid()){owned=network;break}
            delay(100)
        }
        val vpn=owned?:return reject("android_vpn_owner_not_observed")
        fun ownedNow():Boolean{
            if(!current()||connectivityManager.activeNetwork!=vpn)return false
            val caps=connectivityManager.getNetworkCapabilities(vpn)?:return false
            return caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)&&caps.ownerUid==android.os.Process.myUid()
        }
        val before=awgLab.receivedBytes()
        // Existing bounded verification endpoints, on this exact owned VPN
        // Network, never a request on the physical default after a loss.
        val remote=try{withContext(Dispatchers.IO){
            var result=false
            for(url in TunnelVerifier.DEFAULT_PROBE_URLS){
                if(!ownedNow())break
                var opened:java.net.HttpURLConnection?=null
                try{
                    val conn=vpn.openConnection(java.net.URL(url)) as? java.net.HttpURLConnection ?: continue
                    opened=conn
                    conn.instanceFollowRedirects=false;conn.connectTimeout=6000;conn.readTimeout=6000
                    if(conn.responseCode!=200)continue
                    val body=conn.inputStream.use{input->
                        val out=java.io.ByteArrayOutputStream();val buf=ByteArray(1024)
                        while(true){val n=input.read(buf);if(n<0)break;if(n==0)continue
                            if(out.size()+n>16*1024)error("oversize probe");out.write(buf,0,n)}
                        out.toString("UTF-8")
                    }
                    if(TunnelVerifier.parseTrace(body)!=null){result=true;break}
                }catch(e:CancellationException){throw e}catch(_:Exception){}finally{opened?.disconnect()}
            }
            result
        }}catch(e:CancellationException){throw e}catch(_:Exception){false}
        coroutineContext.ensureActive()
        if(!ownedNow())return reject("android_vpn_owner_changed")
        if(!remote)return reject("remote_probe_unconfirmed")
        if(awgLab.handshakeMillis()<=0L)return reject("peer_handshake_unconfirmed")
        if(awgLab.receivedBytes()<=before)return reject("decrypted_payload_unconfirmed")
        if(!awgLab.isRunning())return reject("native_device_stopped")
        directVpnNetwork366=vpn
        org.olcbox.app.vpn.service.engine.AwgControlLab.publish(org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active)
        setStatus(VpnStatus.Connected)
        resetRecoveryState()
        updateNotification("AmneziaWG подключена")
        addLog("AWG native direct TUN: authenticated peer and owned-network traffic verified; routed fallback disabled for this policy")
        startWatchdog()
        return true
    }

    /** User app lists are applied exactly; only this app's internal UID is
     * included for native-network verification/updates (all transport sockets
     * are separately protected and explicitly bound to the physical network). */
    private fun applyDirectAppLists366(builder:Builder,spec:TunSpec):Boolean {
        return when(AndroidSplitTunnelMode.fromValue(spec.splitMode)){
            AndroidSplitTunnelMode.AllApps->true
            AndroidSplitTunnelMode.ProxySelected->{
                val packages=spec.proxyApps.filter{it.isNotBlank()&&it!=packageName}.distinct()
                if(packages.isEmpty())false
                else packages.all{addAllowedApp(builder,it)}&&addAllowedApp(builder,packageName)
            }
            AndroidSplitTunnelMode.BypassSelected->{
                spec.bypassApps.filter{it.isNotBlank()&&it!=packageName}.distinct().all{addDisallowedApp(builder,it)}
            }
        }
    }

    private suspend fun startFullTunnel(''')
edit("        val kept = adoptInterface(fresh, spec, requestedGeneration)","        val kept = adoptInterface(fresh, spec, requestedGeneration)\n        if(kept){directTunInterface366=false;directVpnNetwork366=null;OlcboxVpnState.awgDirectPending366=false}")
edit("        vpnInterface = null\n        // The session ends","        vpnInterface = null\n        directTunInterface366=false;directVpnNetwork366=null;OlcboxVpnState.awgDirectPending366=false\n        // The session ends")
edit("        if(awgOwnerLab){awgLab.stop();awgOwnerLab=false}else engine.stop()","        if(awgOwnerLab){awgLab.stop();awgOwnerLab=false;directVpnNetwork366=null}else engine.stop()")
edit("        if (connectionMode != AndroidConnectionMode.Tun) return true\n        val pfd = vpnInterface ?: return false","        if (connectionMode != AndroidConnectionMode.Tun) return true\n        if(directTunInterface366)return awgLab.isDirect()&&awgLab.isRunning()\n        val pfd = vpnInterface ?: return false")
edit("mode == AndroidConnectionMode.Tun && tun2socksThread?.isAlive != true","mode == AndroidConnectionMode.Tun && !directTunInterface366 && tun2socksThread?.isAlive != true")
edit('if(awgOwnerLab)"AWG running=${awgLab.isRunning()} decrypted_payload_bytes=${awgLab.receivedBytes()}"','if(awgOwnerLab)"AWG path=${if(directTunInterface366)"native_direct" else "routed"} running=${awgLab.isRunning()} received_bytes=${awgLab.receivedBytes()} sent_bytes=${awgLab.sentBytes()}"')
edit("        var powerSample = if (mode == AndroidConnectionMode.Tun) readTun2SocksStats() else null","        val directStall367=org.olcbox.app.vpn.service.engine.AwgDirectStall367()\n        var powerSample = if (mode == AndroidConnectionMode.Tun&&!directTunInterface366) readTun2SocksStats() else null\n        var directTx366=if(directTunInterface366)awgLab.sentBytes()else 0L\n        var directRx366=if(directTunInterface366)awgLab.receivedBytes()else 0L\n        if(directTunInterface366)directStall367.observe(directTx366,directRx366,android.os.SystemClock.elapsedRealtime(),System.currentTimeMillis()){0L}")
edit("        if (powerSample != null) addLog(\"power: baseline age_ms=0 \" + batteryFields())","        if (powerSample != null || directTunInterface366) addLog(\"power: baseline age_ms=0 \" + batteryFields())")
edit("                awgOwnerLab -> \"awg\"","                awgOwnerLab&&directTunInterface366 -> \"awg_native_direct\"\n                awgOwnerLab -> \"awg_routed\"")
edit("                val stats = if (mode == AndroidConnectionMode.Tun) readTun2SocksStats() else null","                val stats = if (mode == AndroidConnectionMode.Tun&&!directTunInterface366) readTun2SocksStats() else null")
edit("                if (!stillCurrent()) return@launch\n                if (mode == AndroidConnectionMode.Tun && stats == null) stallTracker.missingSample()",
"""                if (!stillCurrent()) return@launch
                if(directTunInterface366&&directStall367.observe(awgLab.sentBytes(),awgLab.receivedBytes(),
                    sampleAt,System.currentTimeMillis(),awgLab::handshakeMillis)){
                    if(!stillCurrent())return@launch
                    addLog("Watchdog: direct AWG sent traffic, no received payload and stale authenticated handshake")
                    requestTransportRecovery("AWG native traffic stalled",fullRestart=false,expectedGeneration=watchdogGeneration)
                    return@launch
                }
                if (mode == AndroidConnectionMode.Tun && stats == null) stallTracker.missingSample()""")
edit("                    val previous = powerSample\n                    if (stats != null","                    val previous = powerSample\n                    if(directTunInterface366){\n                        val tx=awgLab.sentBytes();val rx=awgLab.receivedBytes()\n                        val line=\"interval_ms=${sampleAt-powerSampleAt} tx_bytes=${(tx-directTx366).coerceAtLeast(0L)} rx_bytes=${(rx-directRx366).coerceAtLeast(0L)} \"+batteryFields()\n                        addLog(\"power: $line\");Log.i(\"VPNFlowPower\",line)\n                        directTx366=tx;directRx366=rx\n                    }\n                    if (stats != null")
edit("    private fun currentTraffic(): TrafficCounters? =\n        readTun2SocksStats()?.let","    private fun currentTraffic(): TrafficCounters? =\n        if(directTunInterface366&&awgLab.isDirect())TrafficCounters(bytesIn=awgLab.receivedBytes(),bytesOut=awgLab.sentBytes())\n        else readTun2SocksStats()?.let")
edit("        if (status is VpnStatus.Connected) {\n            val (username, password) = upstreamLogin()","        OlcboxVpnState.awgDirectNetwork366=if(status is VpnStatus.Connected&&directTunInterface366)directVpnNetwork366 else null\n        OlcboxVpnState.awgDirectPending366=directTunInterface366&&status !is VpnStatus.Connected\n        if (status is VpnStatus.Connected&&!directTunInterface366) {\n            val (username, password) = upstreamLogin()")
edit("        if (status is VpnStatus.Connected && OlcboxVpnState.channelProbe == null)","        if (status is VpnStatus.Connected && !directTunInterface366 && OlcboxVpnState.channelProbe == null)")
edit("        } else if (status !is VpnStatus.Connected) {\n            OlcboxVpnState.channelProbe?.close()","        } else if (status !is VpnStatus.Connected || directTunInterface366) {\n            OlcboxVpnState.channelProbe?.close()")
p.write_text(s)
q=root/"OlcboxVpnState.kt";s=q.read_text();edit("    @Volatile var channelProxy:","    @Volatile var awgDirectPending366:Boolean=false\n    @Volatile var awgDirectNetwork366:android.net.Network? = null\n    @Volatile var channelProxy:");q.write_text(s)
print("AWG_366_QUALIFIED_NATIVE_DIRECT_ROUTE_APPLIED")
