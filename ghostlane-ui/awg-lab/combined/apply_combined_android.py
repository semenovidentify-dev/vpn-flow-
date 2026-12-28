#!/usr/bin/env python3
"""Wire combined authenticated AWG + opt-in YouTube into the existing one TUN
route selector. Unknown UID and non-local UDP go to the forced AWG endpoint,
never to the common potentially direct Russia/LAN rules."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])
a=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
p=a/"vpn/service/OlcboxVpnService.kt"
s=p.read_text()
def edit(old,new):
 global s
 if s.count(old)!=1:raise SystemExit(f"unsafe combined anchor {s.count(old)}: {old[:120]}")
 s=s.replace(old,new,1)
edit('            awgRequestedLab->"AWG active; YouTube local route not enabled in lab"\n','')
edit('youtubeRequested = experimentStillEnabled && !bySystem && !awgRequestedLab &&','youtubeRequested = experimentStillEnabled && !bySystem &&')
edit('''        if(!awgLab.proveRemotePayload(::current)){failure();return}
        if(!ensureBridge()){failure();return}''','''        if(!awgLab.proveRemotePayload(::current)){failure();return}
        // Opt-in preserved separately from AWG. Start exactly one local
        // engine on validated Wi-Fi only, and reuse the authenticated AWG
        // endpoint for every forced/unknown flow.
        youtubeRequested=YoutubeExperimentPrefs353.enabled(this)
        youtubeOnlyRequested=false
        if(youtubeRequested){
            if(prepareYoutubeSession(requestedGeneration)){failure();return}
            val runtime=youtubeRuntime
            val ticket=youtubeTicket
            if(runtime!=null&&ticket!=null){
                val local=runtime.endpoint(ticket)!=null
                if(!runtime.transitions.ready(ticket,false,local,awgLab.forceEndpoint()!=null)){failure();return}
            }
        }
        if(!ensureBridge()){failure();return}''')
edit('''            stopBridgeForHold();stopMobileAndWait()
            if(requestedGeneration!=generation)return
            control.publish''','''            youtubeRuntime?.transitions?.fence()
            stopBridgeForHold()
            youtubeRuntime?.stop()
            youtubeRuntime=null;youtubeTicket=null;youtubeLocalOnly=false;youtubeAppOnly=false
            YoutubeExperimentControl353.mode(YoutubeExperimentPrefs353.enabled(this),YoutubeExperimentControl353.Mode.Held)
            stopMobileAndWait()
            if(requestedGeneration!=generation)return
            control.publish''')
edit('''        addLog("AWG authenticated path and received traffic verified")
        startWatchdog()''','''        addLog("AWG authenticated path and received traffic verified")
        val localRuntime=youtubeRuntime
        val localTicket=youtubeTicket
        if(localRuntime!=null&&localTicket!=null){
            val ready=localRuntime.endpoint(localTicket)!=null
            YoutubeExperimentControl353.mode(true,if(ready)YoutubeExperimentControl353.Mode.LocalWifi
                else YoutubeExperimentControl353.Mode.StandardRtc)
            if(ready)refreshYoutube369(requestedGeneration,localRuntime,upstream)
            addLog("AWG YouTube classifier: local ready=$ready; unknown traffic forced through authenticated AWG")
        }
        startWatchdog()''')
edit('youtubeLocalOnly=(SmartConnectionControl334.enabled.value || youtubeOnlyRequested) && physical.kind==DpiPhysical.Wifi',
     'youtubeLocalOnly=!awgRequestedLab && (SmartConnectionControl334.enabled.value || youtubeOnlyRequested) && physical.kind==DpiPhysical.Wifi')
edit('youtubeAppOnly=youtubeLocalOnly || (youtubeOnlyRequested && !SmartConnectionControl334.enabled.value)',
     'youtubeAppOnly=!awgRequestedLab && (youtubeLocalOnly || (youtubeOnlyRequested && !SmartConnectionControl334.enabled.value))')
edit('''        val login=runtime.rtcCredentials()
        socksUsername=login.first;socksPassword=login.second''','''        if(!awgRequestedLab){
            val login=runtime.rtcCredentials()
            socksUsername=login.first;socksPassword=login.second
        }''')
edit('if(youtubeRequested && ep?.generation==token)youtubeMediaSignal?.complete(bytes)','''if(youtubeRequested && ep?.generation==token){
                    youtubeMediaSignal?.complete(bytes)
                    YoutubeExperimentControl353.confirmMediaLab()
                }''')
edit('''                            } else startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                        }
                    }
                }
            },onMediaTransport''','''                            } else if(awgRequestedLab && awgOwnerLab){
                                val ownerGeneration=generation
                                scope.launch{restoreAwgForcedYoutubeLab(ownerGeneration,r)}
                            }else startTunnel(isMigration=true,forceFullRestart=true,isRestart=true)
                        }
                    }
                }
            },onMediaTransport''')
edit('''    private fun youtubeRtcReady(ready:Boolean,eligible:Boolean):Boolean {''','''    /** Local worker died; retain AWG and force the previously unclassified
     * traffic through its authenticated endpoint. No recurring restart loop. */
    private suspend fun restoreAwgForcedYoutubeLab(ownerGeneration:Long,runtime:YoutubeRuntime353)=tunnelMutex.withLock{
        if(generation!=ownerGeneration||!awgRequestedLab||!awgOwnerLab||!youtubeRequested||
            runtime!==youtubeRuntime||awgLab.forceEndpoint()==null)return@withLock
        val network=currentNetwork?:return@withLock
        val physical=runtime.physicalNetwork(network)
        if(physical.kind!=DpiPhysical.Wifi||!physical.validated)return@withLock
        val uid=runtime.transitions.read().youtubeUid?:return@withLock
        if(!stopBridge())return@withLock
        runtime.stop()
        coroutineContext.ensureActive()
        if(generation!=ownerGeneration||runtime!==youtubeRuntime||currentNetwork!=network||
            !YoutubeExperimentPrefs353.enabled(this))return@withLock
        val ticket=runtime.transitions.begin(physical,uid,true,true,false,false,false)
        youtubeTicket=ticket;youtubeLocalOnly=false;youtubeAppOnly=false
        if(!runtime.transitions.ready(ticket,false,false,true)||!ensureBridge())return@withLock
        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.StandardRtc)
        addLog("Local YouTube worker stopped; using authenticated AWG route")
    }

    private fun youtubeRtcReady(ready:Boolean,eligible:Boolean):Boolean {''')
edit('if(youtubeUpdateJob?.isCompleted==false || !youtubeRequested || !youtubeLocalOnly ||',
     'if(youtubeUpdateJob?.isCompleted==false || !youtubeRequested || (!youtubeLocalOnly&&!awgOwnerLab) ||')
edit('''        val rtc=old.rtcAllowed && activeCorePort==null && socksUsername.startsWith("obd-ytrtc-v1-") && isActiveTransportRunning()''',
     '''        val rtc=old.rtcAllowed && ((awgRequestedLab&&awgOwnerLab&&awgLab.forceEndpoint()!=null)||
            (activeCorePort==null && socksUsername.startsWith("obd-ytrtc-v1-") && isActiveTransportRunning()))''')
edit('''            val force=runtime!=null && state?.rtcReady==true &&
                login.first.startsWith("obd-ytrtc-v1-") && activeCorePort==null''','''            val awgForce=if(runtime!=null&&state?.rtcReady==true&&awgOwnerLab)awgLab.forceEndpoint() else null
            val force=awgForce!=null || (runtime!=null && state?.rtcReady==true &&
                login.first.startsWith("obd-ytrtc-v1-") && activeCorePort==null)''')
edit('''                    val result = if(routedClassifier!=null)
                        YoutubeHevRoute353().nativeRun''','''                    val result = if(routedClassifier!=null&&awgForce!=null)
                        YoutubeHevRoute353().nativeRunAwg(configFile.absolutePath,nativeFd,local?.port?:0,
                            local?.username,local?.password,awgForce.port,awgForce.login.username,
                            awgForce.login.password,routedClassifier)
                    else if(routedClassifier!=null)
                        YoutubeHevRoute353().nativeRun''')
p.write_text(s)
q=a/"vpn/YoutubeHevRoute353.kt"
s=q.read_text()
old="    internal class Classifier("
assert s.count(old)==1
q.write_text(s.replace(old,'''    external fun nativeRunAwg(configPath:String,fd:Int,localPort:Int,
        localUser:String?,localPass:String?,forcePort:Int,forceUser:String,forcePass:String,classifier:Classifier):Int
'''+old,1))
q=a/"vpn/YoutubeExperimentControl353.kt"
s=q.read_text()
old="    @Synchronized fun holdLocal368(){"
assert s.count(old)==1
q.write_text(s.replace(old,'''    @Synchronized fun confirmMediaLab(){
        val old=current.value
        if(old.enabled&&old.mode==Mode.LocalWifi)current.value=old.copy(mediaConfirmed=true)
    }
'''+old,1))
q=a/"ui/activities/AwgSettingsCardLab.kt"
s=q.read_text()
s=s.replace("Маршрутизация и список приложений общие с Обходусом. Режим YouTube на этом транспорте пока не доступен.",
    "Маршрутизация и список приложений общие с Обходусом. YouTube может использовать локальный режим только по вашему выбору.")
q.write_text(s)
print("AWG_COMBINED_ANDROID_ROUTE_PATCH_PASS")
