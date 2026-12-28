#!/usr/bin/env python3
"""Add start/export-only Go runtime estimates. No new timers or network work."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn"
def edit(path,old,new):
 p=root/path;s=p.read_text();assert s.count(old)==1,(str(p),old,s.count(old))
 p.write_text(s.replace(old,new,1))
edit("service/OlcboxVpnState.kt","    @Volatile var trafficReader:","    @Volatile internal var awgRuntimeReader367:(() -> String?)?=null\n    @Volatile var trafficReader:")
edit("service/OlcboxVpnService.kt","    private fun startWatchdog() {\n        watchdogJob?.cancel()","    private fun startWatchdog() {\n        OlcboxVpnState.awgRuntimeReader367=null\n        watchdogJob?.cancel()")
edit("service/OlcboxVpnService.kt","        val r=org.olcbox.app.vpn.service.engine.AwgControlLab\n        // Explicit startup","        if(status !is VpnStatus.Connected)OlcboxVpnState.awgRuntimeReader367=null\n        val r=org.olcbox.app.vpn.service.engine.AwgControlLab\n        // Explicit startup")
edit("service/OlcboxVpnService.kt","            while (stillCurrent()) {\n                delay(WATCHDOG_INTERVAL_MS)","""            // One passive runtime baseline in the existing IO watchdog start;
            // subsequent read only when the owner exports the journal.
            if(stillCurrent()&&awgOwnerLab){
                val baseline=awgLab.runtimeMetrics367()
                val baselineAt=android.os.SystemClock.elapsedRealtime()
                val directAt=directTunInterface366
                val routeAt=powerRoute367()
                if(baseline!=null&&stillCurrent()){
                    OlcboxVpnState.awgRuntimeReader367={
                        if(generation!=watchdogGeneration||!awgOwnerLab||directTunInterface366!=directAt||powerRoute367()!=routeAt||
                            OlcboxVpnState.status.value !is VpnStatus.Connected)null
                        else awgLab.runtimeMetrics367()?.let { current ->
                            awgRuntimeDelta367(baseline,current,android.os.SystemClock.elapsedRealtime()-baselineAt)?.let{line->"route=${routeAt.label} $line"}
                        }
                    }
                }
            }
            while (stillCurrent()) {
                delay(WATCHDOG_INTERVAL_MS)""")
edit("AndroidVpnManager.kt","        appendLine(org.olcbox.app.vpn.service.exportLiveThreads368())","        appendLine(org.olcbox.app.vpn.service.exportLiveThreads368())\n        OlcboxVpnState.awgRuntimeReader367?.invoke()?.let(::appendLine)")
print("AWG_RUNTIME_367_PASSIVE_BASELINE_AND_MANUAL_EXPORT_APPLIED")
