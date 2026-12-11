#!/usr/bin/env python3
"""322: isolate per-destination direct events from session-wide RTC health."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

BASE = 'sharedUI/src/'
PKG = 'kotlin/org/olcbox/app/vpn/service/'
SERVICE = BASE + 'androidMain/' + PKG + 'OlcboxVpnService.kt'
HELPER = BASE + 'commonMain/' + PKG + 'RtcRecoverySignal.kt'
TEST = BASE + 'commonTest/' + PKG + 'RtcRecoverySignalTest.kt'
SCOPE = {SERVICE, HELPER, TEST}

OLD = '''    private fun handleRtcLine(line: String, expectedGeneration: Long) {
        if (generation != expectedGeneration) return
        val lowerLine = line.lowercase()

        if (lowerLine.contains("ice connection state changed: connected") ||
            lowerLine.contains("peer connection state changed: connected") ||
            lowerLine.contains("socks5 server listening")
        ) {
            if (generation == expectedGeneration) markRtcConnected()
            return
        }

        if (lowerLine.contains("ice connection state changed: failed") ||
            lowerLine.contains("peer connection state changed: failed")
        ) {
            noteRtcFailure(
                reason = "RTC failed",
                fullRestart = shouldRecreateTunnelOnRtcLoss(),
                threshold = RTC_FAILED_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
            return
        }

        if (lowerLine.contains("ice connection state changed: closed") ||
            lowerLine.contains("peer connection state changed: closed")
        ) {
            noteRtcFailure(
                reason = "RTC closed",
                fullRestart = shouldRecreateTunnelOnRtcLoss(),
                threshold = RTC_CLOSED_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
            return
        }

        if (lowerLine.contains("network is unreachable") ||
            lowerLine.contains("use of closed network connection") ||
            lowerLine.contains("read/write on closed pipe")
        ) {
            noteRtcFailure(
                reason = "RTC network path is closed",
                fullRestart = false,
                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
        }
    }'''

NEW = '''    private fun handleRtcLine(line: String, expectedGeneration: Long) {
        if (generation != expectedGeneration) return
        when (RtcRecoverySignal.classify(line)) {
            RtcRecoverySignal.None -> Unit
            RtcRecoverySignal.Connected -> {
                if (generation == expectedGeneration) markRtcConnected()
            }
            RtcRecoverySignal.Failed -> noteRtcFailure(
                reason = "RTC failed",
                fullRestart = shouldRecreateTunnelOnRtcLoss(),
                threshold = RTC_FAILED_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
            RtcRecoverySignal.Closed -> noteRtcFailure(
                reason = "RTC closed",
                fullRestart = shouldRecreateTunnelOnRtcLoss(),
                threshold = RTC_CLOSED_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
            RtcRecoverySignal.IoFailure -> noteRtcFailure(
                reason = "RTC network path is closed",
                fullRestart = false,
                threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD,
                expectedGeneration = expectedGeneration
            )
        }
    }'''

KOTLIN = '''package org.olcbox.app.vpn.service

/** A direct route is not the RTC session: its individual connect failure
 * must never increment or reset the session-wide recovery counter.
 * Keep previous recognition for all other events, and keep the raw journal.
 */
internal enum class RtcRecoverySignal {
    None, Connected, Failed, Closed, IoFailure;

    companion object {
        // Rust logs carry a date/time prefix; plain lines are possible too.
        // Match only the message prefix, not "direct to" inside arbitrary errors.
        private val direct = Regex("""^(?:rtc: )?(?:[0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} )?direct to """)

        fun classify(line: String): RtcRecoverySignal {
            val lower = line.lowercase()
            if ("direct to " in lower && direct.containsMatchIn(lower)) return None
            return when {
                lower.contains("ice connection state changed: connected") ||
                    lower.contains("peer connection state changed: connected") ||
                    lower.contains("socks5 server listening") -> Connected
                lower.contains("ice connection state changed: failed") ||
                    lower.contains("peer connection state changed: failed") -> Failed
                lower.contains("ice connection state changed: closed") ||
                    lower.contains("peer connection state changed: closed") -> Closed
                lower.contains("network is unreachable") ||
                    lower.contains("use of closed network connection") ||
                    lower.contains("read/write on closed pipe") -> IoFailure
                else -> None
            }
        }
    }
}
'''

TESTS = '''package org.olcbox.app.vpn.service

import kotlin.test.Test
import kotlin.test.assertEquals

class RtcRecoverySignalTest {
    @Test fun directFailuresFromDeviceTraceAreNotRtcFailures() {
        // Reproduced message shape; all hosts and times are synthetic.
        val lines = listOf(
            "2026/01/01 00:00:12 direct to node#0123456789ab:443 (name)",
            "2026/01/01 00:00:12 direct to node#0123456789ab:443 failed: Network is unreachable (os error 101)",
            "2026/01/01 00:00:13 direct to node#0123456789ab:443 failed: Network is unreachable (os error 101)",
            "2026/01/01 00:00:14 direct to node#0123456789ab:443 failed: Network is unreachable (os error 101)",
            "direct to example.invalid:443 failed: use of closed network connection",
            "rtc: 2026/01/01 00:00:15 DIRECT TO example.invalid:443 failed: read/write on closed pipe",
            "direct to example.invalid:443 failed: Connection refused (os error 111)"
        )
        assertEquals(List(lines.size) { RtcRecoverySignal.None }, lines.map { RtcRecoverySignal.classify(it) })
    }

    @Test fun realRtcStateChangesStillDriveRecovery() {
        assertEquals(RtcRecoverySignal.Failed, RtcRecoverySignal.classify("2026/01/01 00:00:01 [pc] INFO: ICE connection state changed: failed"))
        assertEquals(RtcRecoverySignal.Failed, RtcRecoverySignal.classify("peer connection state changed: failed"))
        assertEquals(RtcRecoverySignal.Closed, RtcRecoverySignal.classify("ICE connection state changed: closed"))
        assertEquals(RtcRecoverySignal.Closed, RtcRecoverySignal.classify("peer connection state changed: closed"))
        assertEquals(RtcRecoverySignal.Connected, RtcRecoverySignal.classify("ICE connection state changed: connected"))
        assertEquals(RtcRecoverySignal.Connected, RtcRecoverySignal.classify("peer connection state changed: connected"))
        assertEquals(RtcRecoverySignal.Connected, RtcRecoverySignal.classify("SOCKS5 server listening on 127.0.0.1:10808"))
    }

    @Test fun nonDirectIoFailuresKeepExistingRecovery() {
        for (error in listOf("Network is unreachable", "use of closed network connection", "read/write on closed pipe")) {
            assertEquals(RtcRecoverySignal.IoFailure, RtcRecoverySignal.classify("2026/01/01 00:00:00 webrtc: $error"))
        }
        assertEquals(RtcRecoverySignal.IoFailure, RtcRecoverySignal.classify("webrtc: Network is unreachable while trying direct to alternate path"))
        assertEquals(RtcRecoverySignal.None, RtcRecoverySignal.classify("sid=3 tunnel to example.invalid:443"))
        assertEquals(RtcRecoverySignal.None, RtcRecoverySignal.classify("SOCKS5 UDP associate listening on 127.0.0.1:12345"))
    }
}
'''

def patch_service(s):
    if s.count(OLD) != 1:
        raise ValueError('322 exact reviewed RTC handler anchor missing')
    return s.replace(OLD, NEW, 1)

def apply(root):
    p = root / SERVICE
    original = p.read_text()
    out = patch_service(original)
    assert out.count('RtcRecoverySignal.classify(line)') == 1
    assert out.count('threshold = RTC_IO_ERROR_RECOVERY_THRESHOLD') == 1
    assert 'private fun startWatchdog()' in out
    assert 'private const val RTC_IO_ERROR_RECOVERY_THRESHOLD = 3' in out
    assert 'private const val RTC_FAILURE_WINDOW_MS = 6_000L' in out
    assert 'private const val RTC_RECOVERY_GRACE_MS = 2_500L' in out
    assert not (root / HELPER).exists() and not (root / TEST).exists()
    assert set((SERVICE, HELPER, TEST)) == SCOPE
    p.write_text(out)
    (root / HELPER).write_text(KOTLIN)
    (root / TEST).write_text(TESTS)
    print('OBHODUS_322_SOURCE PASS')

def self_test():
    assert patch_service('prefix\n' + OLD + '\nsuffix') == 'prefix\n' + NEW + '\nsuffix'
    for invalid in (NEW, OLD + OLD):
        try:
            patch_service(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('unsafe anchor accepted')
    print('OBHODUS_322_FIXTURE PASS')

def verify_tests(root):
    expected = {'directFailuresFromDeviceTraceAreNotRtcFailures',
                'realRtcStateChangesStillDriveRecovery',
                'nonDirectIoFailuresKeepExistingRecovery'}
    passed = set()
    for path in root.glob('TEST-*RtcRecoverySignalTest.xml'):
        for case in ET.parse(path).iter('testcase'):
            name = case.get('name', '').split('(')[0].split('[')[0]
            if name in expected:
                assert all(case.find(k) is None for k in ('failure', 'error', 'skipped')), case.attrib
                passed.add(name)
    assert passed == expected, expected - passed
    print('OBHODUS_322_JVM_TESTS PASS', sorted(passed))

if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('322 requires assertions')
    if sys.argv[1] == '--self-test':
        self_test()
    elif sys.argv[1] == '--verify-tests':
        verify_tests(Path(sys.argv[2]))
    else:
        apply(Path(sys.argv[1]))
