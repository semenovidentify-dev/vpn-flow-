#!/usr/bin/env python3
"""Narrow 362→363 RTC per-stream failure burst normalization (no timer)."""
from pathlib import Path
import hashlib,sys
root=Path(sys.argv[1])
base=root/'sharedUI/src'
def checked(path,sha):
    p=base/path
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,(p,'unexpected baseline')
    return p,p.read_text()
def one(s,a,b):
    assert s.count(a)==1,(a[:120],s.count(a))
    return s.replace(a,b,1)
p,s=checked('commonMain/kotlin/org/olcbox/app/vpn/service/RtcRecoverySignal.kt','8f7d9f3484925646635af4a55713a64192cdcd51eb4ea8f56fec3f755c12a8fb')
s=one(s,'None, Connected, Failed, Closed, IoFailure;','None, Connected, Failed, Closed, IoFailure, RemoteStreamClosed;')
s=one(s,'        fun classify(line: String): RtcRecoverySignal {','''        // Native tunnel.rs/socks.rs emit one line for EACH failed old SMUX stream.
        // Match only the exact observed remote-not-ready closed-pipe shape; other
        // network/ICE errors retain the ordinary threshold.
        private val remoteStreamClosed = Regex("""^(?:rtc: )?(?:[0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} )?sid=([0-9]+) connect failed: sid=([0-9]+): remote not ready \\(read_err=io: read/write on closed pipe\\)$""")

        fun classify(line: String): RtcRecoverySignal {''')
s=one(s,'            return when {','''            val stream = if ("remote not ready" in lower && "read/write on closed pipe" in lower)
                remoteStreamClosed.matchEntire(lower) else null
            if (stream != null && stream.groupValues[1] == stream.groupValues[2]) return RemoteStreamClosed
            return when {''')
s+='''

/** Native logs are timestamped to one second. A batch of retired streams is
 * one symptom, not N independent path failures. No delayed work is created.
 * Repeated symptoms at least one second apart still count towards existing
 * recovery thresholds. Caller serializes access with the service monitor. */
internal class RtcRemoteStreamBurst363 {
    private var generation: Long? = null
    private var lastAccepted: Long? = null

    fun accept(currentGeneration: Long, nowMs: Long): Boolean {
        if (generation != currentGeneration) {
            generation = currentGeneration
            lastAccepted = null
        }
        val last = lastAccepted
        if (last != null && nowMs - last < 1_000L) return false
        lastAccepted = nowMs
        return true
    }

    fun reset() {
        generation = null
        lastAccepted = null
    }
}
'''
p.write_text(s)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt','5a0e6e516a0bbad0b2e2276529f86f4fa9910024619fcff47f14ffe43f760876')
s=one(s,'    private var rtcFailureCount = 0','    private var rtcFailureCount = 0\n    private val rtcRemoteStreamBurst363 = RtcRemoteStreamBurst363()')
s=one(s,'''            RtcRecoverySignal.IoFailure -> noteRtcFailure(
                reason = "RTC network path is closed",
                fullRestart = false,
                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )''','''            RtcRecoverySignal.IoFailure, RtcRecoverySignal.RemoteStreamClosed -> noteRtcFailure(
                reason = "RTC network path is closed",
                fullRestart = false,
                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration,
                remoteStreamClosed = RtcRecoverySignal.classify(line) == RtcRecoverySignal.RemoteStreamClosed
            )''')
# Classify once in dispatch, preserving existing other cases.
s=one(s,'        when (RtcRecoverySignal.classify(line)) {','        val signal = RtcRecoverySignal.classify(line)\n        when (signal) {')
s=one(s,'remoteStreamClosed = RtcRecoverySignal.classify(line) == RtcRecoverySignal.RemoteStreamClosed','remoteStreamClosed = signal == RtcRecoverySignal.RemoteStreamClosed')
s=one(s,'    private fun markRtcConnected() {','    @Synchronized\n    private fun markRtcConnected() {\n        rtcRemoteStreamBurst363.reset()')
s=one(s,'    private fun resetRtcHealthState() {','    @Synchronized\n    private fun resetRtcHealthState() {\n        rtcRemoteStreamBurst363.reset()')
s=one(s,'''    private fun noteRtcFailure(
        reason: String,
        fullRestart: Boolean,
        threshold: Int,
        expectedGeneration: Long
    )''','''    @Synchronized
    private fun noteRtcFailure(
        reason: String,
        fullRestart: Boolean,
        threshold: Int,
        expectedGeneration: Long,
        remoteStreamClosed: Boolean = false
    )''')
s=one(s,'        if (now - lastRtcConnectedAtMs < RTC_RECOVERY_GRACE_MS) return','        if (now - lastRtcConnectedAtMs < RTC_RECOVERY_GRACE_MS) return\n        if (remoteStreamClosed && !rtcRemoteStreamBurst363.accept(expectedGeneration, now)) return')
p.write_text(s)
p,s=checked('commonTest/kotlin/org/olcbox/app/vpn/service/RtcRecoverySignalTest.kt','a11afdb9a26d47e8c44eaad5477ad152d72d5a0b43649bad49e3d3babfd79dac')
s=s.rstrip()[:-1]+'''
    private fun retired(sid: Int) =
        "rtc: 2026/12/25 19:21:05 sid=$sid connect failed: sid=$sid: remote not ready (read_err=io: read/write on closed pipe)"

    @Test fun oldSmuxBurstIsOnePathSymptomRatherThanFourteen() {
        val burst = RtcRemoteStreamBurst363()
        val accepted = (151..177 step 2).count { sid ->
            assertEquals(RtcRecoverySignal.RemoteStreamClosed, RtcRecoverySignal.classify(retired(sid)))
            burst.accept(7L, 6_472_529L)
        }
        assertEquals(1, accepted)
        // Persistent symptoms can still exceed the existing three-in-six threshold.
        assertEquals(false, burst.accept(7L, 6_473_528L))
        assertEquals(true, burst.accept(7L, 6_473_529L))
        assertEquals(true, burst.accept(7L, 6_474_529L))
        // No carry-over across a new transport/session.
        assertEquals(true, burst.accept(8L, 6_474_530L))
        burst.reset()
        assertEquals(true, burst.accept(8L, 6_474_531L))
    }

    @Test fun actualTransportErrorsAreNotDebouncedAsOldStreams() {
        for (line in listOf(
            "webrtc: Network is unreachable",
            "control stream ended role=client: read/write on closed pipe",
            "OpenStream failed: io: read/write on closed pipe",
            "sid=1 connect failed: sid=2: remote not ready (read_err=io: read/write on closed pipe)",
            "sid=1 connect failed: sid=1: remote not ready (read_err=network is unreachable)"
        )) assertEquals(RtcRecoverySignal.IoFailure, RtcRecoverySignal.classify(line))
        assertEquals(RtcRecoverySignal.Failed, RtcRecoverySignal.classify("ICE connection state changed: failed"))
        assertEquals(RtcRecoverySignal.Closed, RtcRecoverySignal.classify("peer connection state changed: closed"))
    }
}
'''
p.write_text(s)
print("OBHODUS_363_KTALK_STREAM_BURST_SOURCE PASS")
