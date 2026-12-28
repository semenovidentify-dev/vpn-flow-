#!/usr/bin/env python3
"""36.0.7 manual thread CPU interval; reuse only existing verified baselines."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service"
here=pathlib.Path(__file__).resolve().parent
service=root/"OlcboxVpnService.kt"
s=service.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:90],s.count(old))
 s=s.replace(old,new,1)
# Any generation change invalidates a prior pending/read interval. A stopped
# session cannot be confused with the current one in a later export.
replace("        val requestedGeneration = ++generation\n",
        "        val requestedGeneration = ++generation\n        retireThreadCpuBaseline367()\n")
replace("        val cleanupGeneration = ++generation\n",
        "        val cleanupGeneration = ++generation\n        retireThreadCpuBaseline367()\n")
replace('''            // One local-only baseline; no watchdog, polling or new wake lock.
            addLog("power: baseline age_ms=0 route=youtube_local_only " +
                Power331.read(applicationContext, runCatching {
                    getSystemService(Context.BATTERY_SERVICE) as? android.os.BatteryManager
                }.getOrNull()))
            return true''','''            // One local-only baseline; no watchdog, polling or new wake lock.
            val threadBaseline367=beginThreadCpuBaseline367()
            addLog("power: baseline age_ms=0 route=youtube_local_only " +
                Power331.read(applicationContext, runCatching {
                    getSystemService(Context.BATTERY_SERVICE) as? android.os.BatteryManager
                }.getOrNull()))
            withContext(Dispatchers.IO) {
                captureThreadCpuBaseline367(threadBaseline367,ThreadCpuRoute367.YoutubeLocalOnly) {
                    requestedGeneration==generation && youtubeRuntime===runtime &&
                        YoutubeExperimentControl353.state.value.mode==YoutubeExperimentControl353.Mode.LocalWifi &&
                        OlcboxVpnState.status.value is VpnStatus.Connected
                }
            }
            return true''')
replace('''        var previousCpu368:ProcessSample368?=null
        fun batteryFields(): String {''','''        fun powerRoute367():ThreadCpuRoute367 {
            val state363 = youtubeRuntime?.transitions?.read()
            return when {
                awgOwnerLab&&state363?.localReady==true -> ThreadCpuRoute367.AwgWithLocalYoutube
                awgOwnerLab&&directTunInterface366 -> ThreadCpuRoute367.AwgNativeDirect
                awgOwnerLab -> ThreadCpuRoute367.AwgRouted
                state363?.localReady == true && state363.rtcReady -> ThreadCpuRoute367.YoutubeLocalAndRtc
                state363?.localReady == true -> ThreadCpuRoute367.YoutubeLocal
                state363?.rtcReady == true -> ThreadCpuRoute367.YoutubeRtc
                youtubeRequested -> ThreadCpuRoute367.YoutubeWaiting
                else -> ThreadCpuRoute367.Standard
            }
        }
        var previousCpu368:ProcessSample368?=null
        fun batteryFields(): String {''')
replace('''            val state363 = youtubeRuntime?.transitions?.read()
            val route363 = when {
                awgOwnerLab&&state363?.localReady==true -> "awg_with_local_youtube"
                awgOwnerLab&&directTunInterface366 -> "awg_native_direct"
                awgOwnerLab -> "awg_routed"

                state363?.localReady == true && state363.rtcReady -> "youtube_local_and_rtc"
                state363?.localReady == true -> "youtube_local"
                state363?.rtcReady == true -> "youtube_rtc"
                youtubeRequested -> "youtube_waiting"
                else -> "standard"
            }''','''            val route363 = powerRoute367().label''')
replace('''        if (powerSample != null || directTunInterface366) addLog("power: baseline age_ms=0 " + batteryFields())
        // Liveness and diagnostics''','''        val threadRoute367=powerRoute367()
        val threadBaseline367=if (powerSample != null || directTunInterface366) {
            val token=beginThreadCpuBaseline367()
            addLog("power: baseline age_ms=0 " + batteryFields())
            token
        } else {
            retireThreadCpuBaseline367()
            null
        }
        // Liveness and diagnostics''')
replace('''            fun stillCurrent(): Boolean = isActive && generation == watchdogGeneration &&
                OlcboxVpnState.status.value is VpnStatus.Connected
            while (stillCurrent()) {''','''            fun stillCurrent(): Boolean = isActive && generation == watchdogGeneration &&
                OlcboxVpnState.status.value is VpnStatus.Connected
            if(threadBaseline367!=null)captureThreadCpuBaseline367(threadBaseline367,threadRoute367,::stillCurrent)
            while (stillCurrent()) {''')
service.write_text(s)
snapshot=root/"PowerCpuSnapshot363.kt"
old=snapshot.read_text()
assert old.count('internal fun exportLiveThreads368(): String = runCatching {')==1
assert old.count('internal fun processSample368()')==1
snapshot.write_bytes((here/"PowerCpuSnapshot367.kt").read_bytes())
dst=root/"ThreadCpuInterval367.kt"
assert not dst.exists()
dst.write_bytes((here/"ThreadCpuInterval367.kt").read_bytes())
# Preserve existing journal appendLine and watchdog's loop anchor for independent metrics overlay.
manager=root.parent/"AndroidVpnManager.kt"
assert manager.read_text().count("appendLine(org.olcbox.app.vpn.service.exportLiveThreads368())")==1
assert s.count("while (stillCurrent()) {\n                delay(WATCHDOG_INTERVAL_MS)")==1
print("AWG_RC_367_PASSIVE_THREAD_CPU_INTERVAL_APPLIED")

