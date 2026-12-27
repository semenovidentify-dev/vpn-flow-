"""368 cumulative overlay after 367. Fail closed on any touched source drift."""
from pathlib import Path
import sys,hashlib,shutil
here=Path(__file__).parent
root=Path(sys.argv[1])/'sharedUI/src'
def vpn(source):
    return root/source/'kotlin/org/olcbox/app/vpn'
v=vpn('androidMain')
s=v/'service/OlcboxVpnService.kt'
manual=v/'YoutubeManualUpdate353.kt'
control=v/'YoutubeExperimentControl353.kt'
assert not sys.flags.optimize
before={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
    for p in (manual,control,s,v/'YoutubeRuntime353.kt',v/'YoutubeDpiSession353.kt',
              v/'YoutubeWifiProfileKey353.kt',v/'service/PowerCpuSnapshot363.kt',v/'AndroidVpnManager.kt')}
EXPECTED={'androidMain/kotlin/org/olcbox/app/vpn/AndroidVpnManager.kt': 'b0b9a77c1237bd48fd8ee0f02a676db590b77fe3baea9ae7f9db6ec9a2c3aafd',
 'androidMain/kotlin/org/olcbox/app/vpn/YoutubeDpiSession353.kt': 'ece40d08323b1f2b10c7692369641f67de36271ff180ff4e848effdd390c7e10',
 'androidMain/kotlin/org/olcbox/app/vpn/YoutubeExperimentControl353.kt': '0534c5ead4d385f2ab871a02ea9b63897325d443e43aaaabbb5d0a483d9f6070',
 'androidMain/kotlin/org/olcbox/app/vpn/YoutubeManualUpdate353.kt': 'a27e7456500564c7f6dbfef4ec3ede723b1695fc81537c4ef88cd469e6d7dc18',
 'androidMain/kotlin/org/olcbox/app/vpn/YoutubeRuntime353.kt': '3217a6afa98b788fa49a155803db99f2e9f35ca5c24dbd392d6849cf2faab1ce',
 'androidMain/kotlin/org/olcbox/app/vpn/YoutubeWifiProfileKey353.kt': '95c9aa48490b3e4fe2f2f17c68e3ce119e557fe6ed120003f758b38c8ed6d001',
 'androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt': '28299ed21d2e807dd88bca9838a8655f4808f37b95ab96c582c8b5c7e6560f50',
 'androidMain/kotlin/org/olcbox/app/vpn/service/PowerCpuSnapshot363.kt': '05a842ce94b4fa69de314474316e210c9b3bc4147402b52232a1809634e444bd'}
assert before == EXPECTED,'368 baseline source mismatch'
def edit(file,old,new):
    value=file.read_text()
    assert value.count(old)==1,(file,old[:70])
    file.write_text(value.replace(old,new,1))
def install(name,source):
    out=vpn(source)/name
    assert not out.exists()
    out.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(here/name,out)
for name,source in [('YoutubeSafety368.kt','commonMain'),('YoutubeSafety368Test.kt','commonTest'),
    ('UpdateSlot368.kt','jvmAndroidMain'),('UpdateSlot368Test.kt','jvmTest'),('AndroidWifi368.kt','androidMain')]:
    install(name,source)

# All three decisions use the same physical network check. A mixed bearer
# cannot be counted as physical Wi-Fi even if Wi-Fi appears first.
edit(v/'YoutubeRuntime353.kt','''            cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)->DpiPhysical.Wifi
            cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)->DpiPhysical.Cellular''',
'''            cap.hasTransport(NetworkCapabilities.TRANSPORT_VPN)->DpiPhysical.Unknown
            cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)->DpiPhysical.Cellular
            cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)->DpiPhysical.Wifi''')
edit(v/'YoutubeRuntime353.kt','''        return DpiNetwork(kind,n.networkHandle, physical &&''',
'''        if (kind == DpiPhysical.Wifi) return DpiNetwork(kind,n.networkHandle,cap.youtubeEligible368())
        return DpiNetwork(kind,n.networkHandle, physical &&''')
edit(v/'YoutubeDpiSession353.kt','''        return caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)''','''        return caps.youtubeEligible368()''')
edit(v/'YoutubeWifiProfileKey353.kt','''        if(!cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ||
           !cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) ||
           !cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED))return null''','''        if(!cap.youtubeEligible368())return null''')
edit(s,'import org.olcbox.app.vpn.YoutubeRuntime353','''import org.olcbox.app.vpn.YoutubeRuntime353
import org.olcbox.app.vpn.youtubeEligible368
import org.olcbox.app.vpn.ProcessSample368''')
edit(s,'''                runtime.revoke(network)
                val stoppedGeneration''','''                runtime.revoke(network)
                if (youtubeRequested) YoutubeExperimentControl353.holdLocal368()
                val stoppedGeneration''')
edit(s,'''                            stopBridge()
                            runtime.stop()''','''                            // Guard already revoked. Do not retain a local worker behind HEV.
                            stopTun2socks()
                            runtime.stop()
                            stopBridge()''')
edit(s,'''            if (network == currentNetwork || caps.isUsableUpstream()) {''',
'''            if (network == currentNetwork && youtubeRequested && !caps.youtubeEligible368()) {
                val runtime = youtubeRuntime
                val route = runtime?.transitions?.read()
                if (runtime != null && route != null && route.network.kind == DpiPhysical.Wifi &&
                    route.network.validated && route.network.handle == network.networkHandle) {
                    // Revoke on the callback snapshot. A later selection may
                    // already see revalidation of the very same handle.
                    runtime.revoke(network)
                    cancelYoutubeUpdate364()
                    YoutubeExperimentControl353.holdLocal368()
                    if (!caps.isUsableUpstream() ||
                        !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)) {
                        onLost(network)
                        return
                    }
                }
            }
            if (network == currentNetwork || caps.isUsableUpstream()) {''')
# The owner handles explicit updates synchronously. A successful Android
# service dispatch alone is not proof of admission.
edit(control,'    private val disableSignal366=', '''    val updateSlot368=UpdateSlot368()
    private val disableSignal366=''')
edit(control,'        val app=context.applicationContext','''        if(action==UPDATE){
            val live=current.value
            return live.enabled && live.mode==Mode.LocalWifi &&
                live.update!=ManualUpdatePhase353.Testing && live.update!=ManualUpdatePhase353.Fetching &&
                runCatching { updateSlot368.request() }.getOrDefault(false)
        }
        val app=context.applicationContext''')
edit(control,'        current.value=old.copy(enabled=enabled,mode=if(enabled)mode else Mode.Disabled)','''        current.value=if(enabled)old.copy(enabled=true,mode=mode) else State()
    }
    @Synchronized fun holdLocal368(){
        val old=current.value
        if(old.enabled)current.value=old.copy(mode=Mode.Held)''')
edit(control,'        current.value=old.copy(update=phase,lastApplied=date?:old.lastApplied)','''        if(old.enabled)current.value=old.copy(update=phase,lastApplied=date?:old.lastApplied)''')
edit(s,'        YoutubeExperimentControl353.attachDisable366(youtubeDisableOwner366) {','''        YoutubeExperimentControl353.updateSlot368.attach(youtubeDisableOwner366, ::requestYoutubeUpdate)
        YoutubeExperimentControl353.attachDisable366(youtubeDisableOwner366) {''')
edit(s,'        YoutubeExperimentControl353.detachDisable366(youtubeDisableOwner366)','''        YoutubeExperimentControl353.updateSlot368.detach(youtubeDisableOwner366)
        YoutubeExperimentControl353.detachDisable366(youtubeDisableOwner366)''')
edit(s,'''                if(youtubeRuntime!=null && youtubeRequested)requestYoutubeUpdate()
                else if(!shouldRestartForStartCommand())stopSelf(startId)''','''                // No replay of an old strategy request when Android recreates a service.
                if(!shouldRestartForStartCommand() && startOptionsJob?.isActive!=true)stopSelf(startId)''')
edit(s,'    private fun requestYoutubeUpdate(){','''    private fun requestYoutubeUpdate():Boolean {
        if(!YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366) ||
            !youtubeRequested || !YoutubeExperimentPrefs353.enabled(this) || startedBySystem ||
            (Build.VERSION.SDK_INT>=29 && runCatching{isAlwaysOn || isLockdownEnabled}.getOrDefault(true)))
            return false''')
edit(s,'''        if(youtubeUpdateJob?.isCompleted==false)return
        val runtime=youtubeRuntime?:return
        val network=currentNetwork?:return
        val initial=runtime.transitions.read()
        if(!initial.localReady || initial.pending || initial.network.kind!=DpiPhysical.Wifi || !initial.network.validated)return''',
'''        if(youtubeUpdateJob?.isCompleted==false)return false
        val runtime=youtubeRuntime?:return false
        val network=currentNetwork?:return false
        val initial=runtime.transitions.read()
        if(!initial.localReady || initial.pending || initial.network.kind!=DpiPhysical.Wifi ||
            !initial.network.validated || initial.network!=runtime.physicalNetwork(network)) return false''')
edit(s,'''            } finally {youtubeMediaSignal=null}
        }
        // Publish the lazy job before it can finish or an exit can observe it.
        youtubeUpdateJob?.start()''','''            } finally {
                youtubeMediaSignal=null
                // An early return on lost eligibility cannot strand the busy label.
                if (YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366))
                    YoutubeExperimentControl353.cancelPendingUpdate364()
            }
        }
        // Publish the lazy job before it can finish or an exit can observe it.
        return youtubeUpdateJob?.start()==true''')
edit(manual,'                val key=YoutubeWifiProfileKey353.key(context,network,true)', '''                if(!stillCurrent())return@withContext null
                val key=YoutubeWifiProfileKey353.key(context,network,true)''')
edit(manual,'            phase(ManualUpdatePhase353.Applied,now*1000)','''            val saved=s.lastWorking(s.begin(operation,key),operation)
            if(stillCurrent())phase(ManualUpdatePhase353.Applied,saved?.verifiedEpochSeconds?.times(1000L))''')
# Preserve completed/failed status when the updater returns; refresh version
# only when verified data was read. Keep URL and even network fingerprints out.
edit(manual,'            if(source.candidates.isEmpty())', '''            org.olcbox.app.vpn.service.OlcboxVpnState.addLog(
                "YouTube strategies: source=${source.origin.tag} accepted=${source.candidates.size} rows=${source.totalRows}")
            if(source.candidates.isEmpty())''')
shutil.copyfile(here/'power.kt',v/'service/PowerCpuSnapshot363.kt')
edit(v/'AndroidVpnManager.kt','        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)',
'''        appendLine(org.olcbox.app.vpn.service.exportLiveThreads368())
        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)''')
edit(s,'        fun batteryFields(): String {','''        var previousCpu368:ProcessSample368?=null
        fun batteryFields(): String {
            val sample=processSample368()
            val interval=sample.interval(previousCpu368)
            previousCpu368=sample
            val provider=when(OlcboxVpnState.activeLocation?.bypassProvider) {
                "mtslink" -> "mtslink"
                "ktalk" -> "ktalk"
                "dion" -> "dion"
                else -> "other"
            }''')
edit(s,'            return "route=$route363 " + Power331.read(applicationContext, batteryManager)',
'''            return "route=$route363 provider=$provider network=${currentNetworkTransport?.name ?: "unknown"} " +
                "$interval " + Power331.read(applicationContext, batteryManager, sample)''')
edit(s,'    fun read(context: android.content.Context, manager: android.os.BatteryManager?): String {',
'''    fun read(context: android.content.Context, manager: android.os.BatteryManager?,
        sample:ProcessSample368=processSample368()): String {''')
edit(s, 'return fields(level, raw, charging, temperature) + " " + powerCpuSnapshot363()',
        'return fields(level, raw, charging, temperature) + " " + powerCpuSnapshot363(sample)')
print('368_ANDROID_GUARDED_WIFI_UPDATE_POWER PASS')
