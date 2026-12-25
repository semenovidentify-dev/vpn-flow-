#!/usr/bin/env python3
"""Event-only recovery for standalone YouTube bridge, passive power attribution."""
from pathlib import Path
import sys,hashlib
base=Path(sys.argv[1])/'sharedUI/src'
def checked(path,sha):
 p=base/path
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,(p,'unexpected baseline')
 return p,p.read_text()
def one(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt','6d3414db48287d8a46c42a224c4031500f08472415568903995af9a1b07fc463')
s=one(s,'''            val dispatched = android.os.SystemClock.elapsedRealtime()
            val run = thread(name = "OlcboxTun2Socks", isDaemon = true) {''','''            val dispatched = android.os.SystemClock.elapsedRealtime()
            val bridgeGeneration363 = generation
            val standaloneYoutube363 = youtubeLocalOnly && runtime != null && ticket != null
            val run = thread(name = "OlcboxTun2Socks", isDaemon = true) {''')
s=one(s,'''                    tun2socksStarted = false
                }
            }
            tun2socksRun.started(run)''','''                    tun2socksStarted = false
                    // Standalone YouTube intentionally has no RTC watchdog.
                    // A native bridge return must not leave the UI connected
                    // with a dead bridge. One event, not another polling job.
                    if (standaloneYoutube363 && runtime != null && ticket != null &&
                        !tun2socksStopRequested.get()) scope.launch {
                        // The startup/manual transition publishes its final state
                        // before we decide which generation owns the exit.
                        tunnelMutex.withLock {
                            synchronized(this@OlcboxVpnService) {
                                val state363 = runtime.transitions.read()
                                val status363 = OlcboxVpnState.status.value
                                if (localYoutubeBridgeRecovery363(
                                        generationCurrent = generation == bridgeGeneration363,
                                        localCurrent = youtubeRequested && youtubeLocalOnly && youtubeRuntime === runtime,
                                        ticketCurrent = youtubeTicket == ticket && state363.generation == ticket.generation &&
                                            !state363.pending && state363.localReady,
                                        intentionallyStopped = tun2socksStopRequested.get(),
                                        updating = youtubeUpdateJob?.isActive == true,
                                        activeStatus = status363 is VpnStatus.Connected || status363 is VpnStatus.Reconnecting
                                    )) {
                                    runtime.transitions.fence()
                                    YoutubeExperimentControl353.mode(true, YoutubeExperimentControl353.Mode.Held)
                                    addLog("YouTube local bridge exited; scheduling recovery")
                                    waitAndRetry361(bridgeGeneration363, "Waiting for tunnel",
                                        "local YouTube bridge exited", RetryStart361(true, true, true))
                                }
                            }
                        }
                    }
                }
            }
            tun2socksRun.started(run)''')
s=one(s,'''            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.LocalWifi)
            return true
        }''','''            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.LocalWifi)
            // One local-only baseline; no watchdog, polling or new wake lock.
            addLog("power: baseline age_ms=0 route=youtube_local_only " +
                Power331.read(applicationContext, runCatching {
                    getSystemService(Context.BATTERY_SERVICE) as? android.os.BatteryManager
                }.getOrNull()))
            return true
        }''')
s=one(s,'''        fun batteryFields(): String = Power331.read(applicationContext, batteryManager)''','''        fun batteryFields(): String {
            val state363 = youtubeRuntime?.transitions?.read()
            val route363 = when {
                state363?.localReady == true && state363.rtcReady -> "youtube_local_and_rtc"
                state363?.localReady == true -> "youtube_local"
                state363?.rtcReady == true -> "youtube_rtc"
                youtubeRequested -> "youtube_waiting"
                else -> "standard"
            }
            return "route=$route363 " + Power331.read(applicationContext, batteryManager)
        }''')
s=one(s,'''        return fields(level, raw, charging, temperature)
    }''','''        return fields(level, raw, charging, temperature) + " " + powerCpuSnapshot363()
    }''')
p.write_text(s)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/AndroidVpnManager.kt','f3dfcc825e7c798f175283c4d1c251da8d30c6f7b3b8481b5103f1c5d90e6026')
s=one(s,'''        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)''','''        appendLine("Power snapshot: youtube_mode=${YoutubeExperimentControl353.state.value.mode.name} " +
            org.olcbox.app.vpn.service.powerCpuSnapshot363())
        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)''')
p.write_text(s)
p=base/'androidMain/kotlin/org/olcbox/app/vpn/service/PowerCpuSnapshot363.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn.service

/** Cumulative process CPU (includes native threads) and elapsed time. The
 * difference between samples of the same process is useful for comparisons;
 * it is not a measurement of battery current. Existing reads/export only. */
internal fun powerCpuSnapshot363(): String =
    "process_cpu_ms=${android.os.Process.getElapsedCpuTime()} elapsed_realtime_ms=${android.os.SystemClock.elapsedRealtime()}"
''')
p=base/'commonMain/kotlin/org/olcbox/app/vpn/service/LocalYoutubeBridgeRecovery363.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn.service

/** Unexpected standalone bridge exit belongs only to its still-live route.
 * The manual updater owns trial/restore recovery, so don't race its work. */
internal fun localYoutubeBridgeRecovery363(
    generationCurrent: Boolean, localCurrent: Boolean, ticketCurrent: Boolean,
    intentionallyStopped: Boolean, updating: Boolean, activeStatus: Boolean
): Boolean = generationCurrent && localCurrent && ticketCurrent &&
    !intentionallyStopped && !updating && activeStatus
''')
p=base/'commonTest/kotlin/org/olcbox/app/vpn/service/LocalYoutubeBridgeRecovery363Test.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn.service

import kotlin.test.Test
import kotlin.test.assertEquals

class LocalYoutubeBridgeRecovery363Test {
    @Test fun onlyCurrentUnexpectedStandaloneExitRecovers() {
        for (mask in 0 until 64) {
            val b = List(6) { mask and (1 shl it) != 0 }
            assertEquals(mask == 39, localYoutubeBridgeRecovery363(
                b[0], b[1], b[2], b[3], b[4], b[5]), "mask=$mask")
        }
    }
}
''')
print("OBHODUS_363_LOCAL_BRIDGE_AND_PASSIVE_POWER_SOURCE PASS")
