#!/usr/bin/env python3
"""323: bounded routine RTC log sampling and exact export deduplication."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
BASE = 'sharedUI/src/'
PKG = 'kotlin/org/olcbox/app/'
STATE = BASE + 'androidMain/' + PKG + 'vpn/service/OlcboxVpnState.kt'
HELPER = BASE + 'commonMain/' + PKG + 'log/RoutineRtcJournal.kt'
EXPORT = BASE + 'commonMain/' + PKG + 'log/LogsExport.kt'
SCRUB = BASE + 'commonMain/' + PKG + 'log/LogScrubber.kt'
TEST = BASE + 'commonTest/' + PKG + 'log/CompactJournalTest.kt'
HEAD_TEST = BASE + 'jvmTest/' + PKG + 'log/LogsExportTest.kt'
RUST_HEAD_TEST = BASE + 'commonTest/' + PKG + 'log/LogScrubberRustLinesTest.kt'
SCOPE = {STATE, HELPER, EXPORT, SCRUB, TEST, HEAD_TEST, RUST_HEAD_TEST}

def one(s, old, new):
    assert s.count(old) == 1, old[:100]
    return s.replace(old, new, 1)

KOTLIN = '''package org.olcbox.app.log

/** Only these exact routine opening events may be sampled. Error text,
 * direct routing decisions, lifecycle and recovery events are never sampled.
 * No clocks, address caches, background work or transport state.
 */
internal object RoutineRtcJournal {
    private val routine = Regex("""^rtc: [0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} (?:sid=[0-9]+ tunnel to [^\\s]+|SOCKS5 UDP associate listening on 127\\.0\\.0\\.1:[0-9]+)$""")

    fun isRoutine(line: String): Boolean =
        line.startsWith("rtc: ") &&
            (" tunnel to " in line || "SOCKS5 UDP associate listening on " in line) &&
            routine.matches(line)

    // The first eight events stay intact. Thereafter retain one in four.
    // Atomic sequence allocation is owned by the Android log producer.
    fun keep(sequence: Long): Boolean = sequence <= 8L || sequence % 4L == 0L
}
'''

def patch_state(s):
    s = one(s, 'import org.olcbox.app.log.LogScrubber\n',
            'import org.olcbox.app.log.LogScrubber\nimport org.olcbox.app.log.RoutineRtcJournal\nimport java.util.concurrent.atomic.AtomicLong\n')
    s = one(s, '    fun addLog(msg: String) {\n',
            '''    private val routineLogSequence = AtomicLong()

    fun addLog(msg: String) {
        // Sample only exact routine stream/listener notices before redaction,
        // logcat and the bounded StateFlow snapshot. Raw RTC health parsing is
        // performed separately by the engine and is not affected.
        if (RoutineRtcJournal.isRoutine(msg) &&
            !RoutineRtcJournal.keep(routineLogSequence.incrementAndGet())) return
''')
    assert s.count('appendBoundedLog(it, safe, MAX_LOG_ENTRIES)') == 1
    assert s.count('LogScrubber.default.scrub(msg)') == 1
    assert s.count('Log.d(TAG, safe)') == 1
    return s

def patch_export(s):
    s = one(s, '''        logs.forEachIndexed { index, line ->
            appendLine("\${index + 1}. \${LogScrubber.default.scrub(line)}")
        }'''.replace('\\$', '$'), '''        // Store only scrubbed strings in the temporary comparison set.
        val seen = HashSet<String>(logs.size)
        logs.forEachIndexed { index, line ->
            val safe = LogScrubber.default.scrub(line)
            seen.add(safe)
            appendLine("\${index + 1}. $safe")
        }'''.replace('\\$', '$'))
    return one(s, '            lines.forEach { appendLine(LogScrubber.default.scrub(it)) }',
               '''            var rustSection = false
            for (line in lines) {
                if (line == "--- Rust core ---") rustSection = true
                else if (line.startsWith("--- ")) rustSection = false
                val safe = LogScrubber.default.scrub(line)
                // Android's Rust section is a second snapshot of the app log.
                // Keep its heading, pin and any new lines from a later snapshot.
                if (rustSection && (safe.startsWith("rtc: ") ||
                        safe.startsWith("core: ") || safe.contains("Rust core") ||
                        safe.contains("Rust olcRTC")) && safe in seen) continue
                appendLine(safe)
            }''')

TESTS = '''package org.olcbox.app.log

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CompactJournalTest {
    @Test fun onlyExactRoutineOpeningEventsAreSampled() {
        val p = "rtc: 2026/01/01 00:00:00 "
        assertTrue(RoutineRtcJournal.isRoutine(p + "sid=3 tunnel to example.invalid:443"))
        assertTrue(RoutineRtcJournal.isRoutine(p + "SOCKS5 UDP associate listening on 127.0.0.1:12345"))
        for (msg in listOf(
            "sid=3 tunnel to example.invalid:443 failed: Network is unreachable",
            "direct to example.invalid:443 (name)",
            "direct to example.invalid:443 failed: Network is unreachable (os error 101)",
            "[pc] INFO: ICE connection state changed: failed",
            "SOCKS5 UDP associate listening on 127.0.0.1:12345 error",
            "SOCKS5 server listening on 127.0.0.1:10808",
            "session opened", "RTC failed; reconnecting transport"
        )) assertFalse(RoutineRtcJournal.isRoutine(p + msg), msg)
        assertFalse(RoutineRtcJournal.isRoutine("VPN transport reconnected"))
    }

    @Test fun samplingPreservesFirstEightAndThenOneInFour() {
        assertTrue((1L..8L).all { RoutineRtcJournal.keep(it) })
        assertEquals(23, (9L..100L).count { RoutineRtcJournal.keep(it) })
        assertEquals(31, (1L..100L).count { RoutineRtcJournal.keep(it) })
    }

    @Test fun exportOmitsOnlyAlreadyPresentRustLines() {
        val repeated = "rtc: direct to example.invalid:443 failed: Network is unreachable"
        val new = "rtc: ICE connection state changed: failed"
        val report = LogsExport.build(listOf(repeated, repeated), listOf(
            "App version: 35.6.323", "--- Rust core ---", "ghostlane-core 123456789abc",
            repeated, new, "--- other ---", repeated
        ), null)
        assertEquals(3, report.lines().count { "Network is unreachable" in it })
        assertTrue(report.contains(new))
        assertTrue(report.contains("App version: 35.6.323"))
        assertTrue(report.contains("ghostlane-core 123456789abc"))
        assertFalse(report.contains("example.invalid"))
    }

    @Test fun batterySnapshotPrecedesNumberedEntries() {
        val metadata = listOf("App version: 35.6.323", "App build: 123", "Device: Pixel 10; API: 37",
            "Battery temperature (snapshot): 35.0 C", "Battery level (snapshot): 18%", "Power source: unplugged")
        val report = LogsExport.build(listOf("VPN connected"), metadata + "--- Rust core ---", null)
        assertTrue(report.indexOf("Battery temperature (snapshot): 35.0 C") < report.indexOf("1. VPN connected"))
        assertEquals(1, report.lines().count { it.startsWith("Battery temperature") })
    }

    @Test fun journalTitleAndSamplingNoticeAreExplicit() {
        val report = LogsExport.build(emptyList(), emptyList(), null)
        assertTrue(report.startsWith("Obhodus application logs"))
        assertTrue(report.contains("Routine RTC openings sampled"))
    }
}
'''

def apply(root):
    paths = {}
    paths[STATE] = patch_state((root / STATE).read_text())
    paths[EXPORT] = patch_export((root / EXPORT).read_text())
    paths[SCRUB] = one((root / SCRUB).read_text(), 'add("Ghostlane application logs")', 'add("Obhodus application logs")')
    # Preserve the three established header positions; append the sampling notice
    # after numbered entries, rather than altering the export header contract.
    paths[EXPORT] = one(paths[EXPORT], '        // Scrubbed like every other line:',
                        '        appendLine("Routine RTC openings sampled on Android: first 8, then 1 in 4")\n        // Scrubbed like every other line:')
    # Android diagnostic snapshots are six allowlisted lines. Place them
    # before the long journal, so chat truncation does not lose temperature.
    paths[EXPORT] = one(paths[EXPORT], '        appendLine()\n        // Store only scrubbed strings',
        '''        val lines = diagnostics.map { it.trim() }.filter { it.isNotEmpty() }
        val prefixes = listOf("App version: ", "App build: ", "Device: ",
            "Battery temperature (snapshot): ", "Battery level (snapshot): ", "Power source: ")
        val snapshot = lines.take(prefixes.size).takeIf { head ->
            head.size == prefixes.size && head.zip(prefixes).all { (line, prefix) -> line.startsWith(prefix) }
        }.orEmpty()
        if (snapshot.isNotEmpty()) {
            appendLine()
            snapshot.forEach { appendLine(LogScrubber.default.scrub(it)) }
        }
        appendLine()
        // Store only scrubbed strings''')
    paths[EXPORT] = one(paths[EXPORT], '        val lines = diagnostics.map { it.trim() }.filter { it.isNotEmpty() }\n        if (lines.isNotEmpty()) {',
        '        val remaining = lines.drop(snapshot.size)\n        if (remaining.isNotEmpty()) {')
    paths[EXPORT] = one(paths[EXPORT], '            for (line in lines) {', '            for (line in remaining) {')
    paths[HEAD_TEST] = one((root / HEAD_TEST).read_text(), 'assertEquals("Ghostlane application logs", out[0])',
                            'assertEquals("Obhodus application logs", out[0])')
    # Keep both core-pin and invalid-pin assertions intact; only the product
    # name changed. All three expected title strings must be updated.
    old_head = (root / RUST_HEAD_TEST).read_text()
    assert old_head.count('"Ghostlane application logs"') == 3
    paths[RUST_HEAD_TEST] = old_head.replace('"Ghostlane application logs"', '"Obhodus application logs"')
    assert not (root / HELPER).exists() and not (root / TEST).exists()
    paths[HELPER] = KOTLIN
    paths[TEST] = TESTS
    assert paths.keys() == SCOPE
    for p,s in paths.items():
        (root / p).write_text(s)
    print('OBHODUS_323_SOURCE PASS', len(paths))

def self_test():
    assert 'RoutineRtcJournal.keep' in patch_state('import org.olcbox.app.log.LogScrubber\n    fun addLog(msg: String) {\nappendBoundedLog(it, safe, MAX_LOG_ENTRIES)\nLogScrubber.default.scrub(msg)\nLog.d(TAG, safe)')
    print('OBHODUS_323_FIXTURE PASS')

def verify_tests(root):
    expected = {'onlyExactRoutineOpeningEventsAreSampled', 'samplingPreservesFirstEightAndThenOneInFour',
                'exportOmitsOnlyAlreadyPresentRustLines', 'journalTitleAndSamplingNoticeAreExplicit', 'batterySnapshotPrecedesNumberedEntries'}
    passed = set()
    for path in root.glob('TEST-*CompactJournalTest.xml'):
        for case in ET.parse(path).iter('testcase'):
            name = case.get('name', '').split('(')[0].split('[')[0]
            if name in expected:
                assert all(case.find(k) is None for k in ('failure','error','skipped')), case.attrib
                passed.add(name)
    assert passed == expected, expected - passed
    legacy = {'theLogsHeadNamesTheCorePin', 'aBuildWithoutARustCoreNamesNone'}
    legacy_passed = set()
    for path in root.glob('TEST-*LogScrubberRustLinesTest.xml'):
        for case in ET.parse(path).iter('testcase'):
            name = case.get('name', '').split('(')[0].split('[')[0]
            if name in legacy:
                assert all(case.find(k) is None for k in ('failure','error','skipped')), case.attrib
                legacy_passed.add(name)
    assert legacy_passed == legacy, legacy - legacy_passed
    print('OBHODUS_323_JVM_TESTS PASS', sorted(passed | legacy_passed))

if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('323 requires assertions')
    if sys.argv[1] == '--self-test':
        self_test()
    elif sys.argv[1] == '--verify-tests':
        verify_tests(Path(sys.argv[2]))
    else:
        apply(Path(sys.argv[1]))
