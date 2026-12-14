#!/usr/bin/env python3
"""329 app-only candidate: expose existing watchdog intervals and battery readings."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
BASE = "sharedUI/src/"
PKG = "kotlin/org/olcbox/app/"
SERVICE = BASE + "androidMain/" + PKG + "vpn/service/OlcboxVpnService.kt"
TEST = BASE + "commonTest/" + PKG + "log/CompactJournalTest.kt"
SCOPE = {SERVICE, TEST}

def one(s, old, new):
    assert s.count(old) == 1, old[:120]
    return s.replace(old, new, 1)

START = """        var powerSampleAt = android.os.SystemClock.elapsedRealtime()
        // Liveness and diagnostics use blocking Socket I/O."""
START_NEW = """        var powerSampleAt = android.os.SystemClock.elapsedRealtime()
        val powerWatchdogStartedAt = powerSampleAt
        val batteryManager = if (mode == AndroidConnectionMode.Tun) runCatching {
            getSystemService(Context.BATTERY_SERVICE) as? android.os.BatteryManager
        }.getOrNull() else null
        fun batteryProperty(property: Int, valid: IntRange): String =
            runCatching { batteryManager?.getIntProperty(property) }.getOrNull()
                ?.takeIf { it in valid }?.toString() ?: "unknown"
        fun batteryFields(): String {
            val level = batteryProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY, 0..100)
            val charge = batteryProperty(android.os.BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER, 1..Int.MAX_VALUE)
            val charging = if (android.os.Build.VERSION.SDK_INT >= 23) {
                runCatching { batteryManager?.isCharging }.getOrNull()?.toString() ?: "unknown"
            } else "unknown"
            return "battery_pct=$level charge_uah=$charge charging_at_sample=$charging"
        }
        // Baseline for this watchdog instance. No new timer or network I/O.
        if (powerSample != null) addLog("power: baseline age_ms=0 " + batteryFields())
        // Liveness and diagnostics use blocking Socket I/O."""
LOG = """                        Log.i("VPNFlowPower", "interval_ms=${sampleAt - powerSampleAt} interactive=$interactive " +
                            "wake_lock=${wakeLock?.isHeld == true} tx_packets=${stats.txPackets - previous.txPackets} " +
                            "rx_packets=${stats.rxPackets - previous.rxPackets} tx_bytes=${stats.txBytes - previous.txBytes} " +
                            "rx_bytes=${stats.rxBytes - previous.rxBytes}")"""
LOG_NEW = """                        val powerLine = "interval_ms=${sampleAt - powerSampleAt} interactive=$interactive " +
                            "wake_lock=${wakeLock?.isHeld == true} tx_packets=${stats.txPackets - previous.txPackets} " +
                            "rx_packets=${stats.rxPackets - previous.rxPackets} tx_bytes=${stats.txBytes - previous.txBytes} " +
                            "rx_bytes=${stats.rxBytes - previous.rxBytes} age_ms=${sampleAt - powerWatchdogStartedAt} " +
                            batteryFields()
                        Log.i("VPNFlowPower", powerLine)
                        // The regular Copy/Share report now includes this already scheduled sample.
                        addLog("power: $powerLine")"""
RESET = """                    powerSample = stats
                    powerSampleAt = sampleAt"""
RESET_NEW = """                    if (stats != null && (previous == null ||
                        stats.txPackets < previous.txPackets || stats.rxPackets < previous.rxPackets ||
                        stats.txBytes < previous.txBytes || stats.rxBytes < previous.rxBytes)) {
                        addLog("power: counters_reset age_ms=${sampleAt - powerWatchdogStartedAt} " + batteryFields())
                    }
                    powerSample = stats
                    powerSampleAt = sampleAt"""
TEST_ANCHOR = "    @Test fun batterySnapshotPrecedesNumberedEntries() {"
TEST_NEW = """    @Test fun powerSamplesRemainInSharedJournalWithoutRtcSampling() {
        val baseline = "power: baseline age_ms=0 battery_pct=80 charge_uah=3200000 charging_at_sample=false"
        val sample = "power: interval_ms=300000 interactive=false wake_lock=false tx_packets=7 " +
            "rx_packets=9 tx_bytes=1200 rx_bytes=2400 age_ms=300000 battery_pct=79 " +
            "charge_uah=3150000 charging_at_sample=false"
        val unknown = "power: counters_reset age_ms=600000 battery_pct=unknown charge_uah=unknown charging_at_sample=unknown"
        for (line in listOf(baseline, sample, unknown)) {
            assertFalse(RoutineRtcJournal.isRoutine(line))
            assertFalse(RoutineRtcJournal.isDirectNameNotice(line))
        }
        val report = LogsExport.build(listOf(baseline, sample, unknown), emptyList(), null)
        assertTrue(report.contains(baseline))
        assertTrue(report.contains(sample))
        assertTrue(report.contains(unknown))
    }

""" + TEST_ANCHOR

def patch_service(s):
    s = one(s, START, START_NEW)
    s = one(s, LOG, LOG_NEW)
    return one(s, RESET, RESET_NEW)

def apply(root):
    root = Path(root)
    src = patch_service((root / SERVICE).read_text())
    test = one((root / TEST).read_text(), TEST_ANCHOR, TEST_NEW)
    assert src.count("POWER_SAMPLE_INTERVAL_MS = 5 * 60_000L") == 1
    assert src.count("WATCHDOG_INTERVAL_MS = 15_000L") == 1
    (root / SERVICE).write_text(src)
    (root / TEST).write_text(test)
    print("OBHODUS_329_POWER_JOURNAL_SOURCE PASS")

def self_test():
    s = patch_service(START + "\n" + LOG + "\n" + RESET)
    assert s.count('addLog("power:') == 3
    assert s.count('Log.i("VPNFlowPower", powerLine)') == 1
    assert "delay(" not in s and "launch {" not in s
    assert 'fun powerSamplesRemainInSharedJournalWithoutRtcSampling' in one(TEST_ANCHOR, TEST_ANCHOR, TEST_NEW)
    print("OBHODUS_329_POWER_JOURNAL_FIXTURE PASS")

def verify_tests(root):
    name = "powerSamplesRemainInSharedJournalWithoutRtcSampling"
    found = False
    for p in Path(root).glob("TEST-*CompactJournalTest.xml"):
        for t in ET.parse(p).iter("testcase"):
            if t.get("name", "").split("(")[0].split("[")[0] == name:
                assert all(t.find(k) is None for k in ("failure", "error", "skipped"))
                found = True
    assert found, name
    print("OBHODUS_329_POWER_JOURNAL_JVM PASS")

if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("assertions required")
    if sys.argv[1] == "--self-test":
        self_test()
    elif sys.argv[1] == "--verify-tests":
        verify_tests(sys.argv[2])
    else:
        apply(sys.argv[1])
