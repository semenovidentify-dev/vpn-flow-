#!/usr/bin/env python3
"""325 app-only: independently sample exact direct name route notices."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
BASE = 'sharedUI/src/'
PKG = 'kotlin/org/olcbox/app/'
STATE = BASE + 'androidMain/' + PKG + 'vpn/service/OlcboxVpnState.kt'
HELPER = BASE + 'commonMain/' + PKG + 'log/RoutineRtcJournal.kt'
EXPORT = BASE + 'commonMain/' + PKG + 'log/LogsExport.kt'
TEST = BASE + 'commonTest/' + PKG + 'log/CompactJournalTest.kt'
SCOPE = {STATE, HELPER, EXPORT, TEST}

def one(s, old, new):
    assert s.count(old) == 1, old[:100]
    return s.replace(old, new, 1)

STATE_OLD = '    private val routineLogSequence = AtomicLong()\n'
STATE_NEW = STATE_OLD + '    private val directRouteLogSequence = AtomicLong()\n'
FILTER_OLD = '            !RoutineRtcJournal.keep(routineLogSequence.incrementAndGet())) return\n'
FILTER_NEW = FILTER_OLD + '''        // Only the exact pre-dial name route notice is sampled; failures,
        // other route types, lifecycle and raw health parsing stay untouched.
        if (RoutineRtcJournal.isDirectNameNotice(msg) &&
            !RoutineRtcJournal.keep(directRouteLogSequence.incrementAndGet())) return
'''
HELPER_OLD = '    // The first eight events stay intact. Thereafter retain one in four.'
HELPER_NEW = r'''    private val directName = Regex("""^rtc: [0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} direct to [^\s]+ \(name\)$""")

    fun isDirectNameNotice(line: String): Boolean =
        line.startsWith("rtc: ") && line.endsWith(" (name)") &&
            " direct to " in line && directName.matches(line)

''' + HELPER_OLD
NOTICE_OLD = '        appendLine("Routine RTC openings sampled on Android: first 8, then 1 in 4")'
NOTICE_NEW = NOTICE_OLD + '\n        appendLine("Direct name route notices sampled independently: first 8, then 1 in 4; failures retained")'
TEST_OLD = '    @Test fun journalTitleAndSamplingNoticeAreExplicit() {'
TEST_NEW = '''    @Test fun onlyExactDirectNameNoticesAreSampled() {
        val p = "rtc: 2026/12/11 18:34:24 "
        assertTrue(RoutineRtcJournal.isDirectNameNotice(p + "direct to example.invalid:443 (name)"))
        assertTrue(RoutineRtcJournal.isDirectNameNotice(p + "direct to example.invalid:7 (name)"))
        for (msg in listOf(
            "direct to example.invalid:443 failed: Connection refused (os error 111)",
            "direct to example.invalid:7 failed: Network is unreachable (os error 101)",
            "direct to example.invalid:443 (name) failed",
            "direct to example.invalid:443 (ip)",
            "direct udp to example.invalid:443",
            "sid=41 connect failed: remote not ready",
            "[pc] INFO: ICE connection state changed: failed",
            "direct to example.invalid:443 (name) trailing"
        )) assertFalse(RoutineRtcJournal.isDirectNameNotice(p + msg), msg)
        assertFalse(RoutineRtcJournal.isDirectNameNotice("direct to example.invalid:443 (name)"))
    }

    @Test fun directSamplingNoticeIsExplicitAndErrorsRemainExportable() {
        val failure = "rtc: 2026/12/11 18:34:24 direct to example.invalid:443 failed: Connection refused (os error 111)"
        val report = LogsExport.build(listOf(failure, failure), emptyList(), null)
        assertTrue(report.contains("Direct name route notices sampled independently"))
        assertEquals(2, report.lines().count { "Connection refused (os error 111)" in it })
        assertFalse(report.contains("example.invalid"))
    }

''' + TEST_OLD

def patch_state(s):
    return one(one(s, STATE_OLD, STATE_NEW), FILTER_OLD, FILTER_NEW)

def patch_helper(s):
    # The legacy isRoutine classifier remains unchanged.
    s = one(s, ' * direct routing decisions, lifecycle and recovery events are never sampled.',
            ' * lifecycle and recovery events are never sampled; direct name notices use a separate classifier.')
    return one(s, HELPER_OLD, HELPER_NEW)

def apply(root):
    paths = {STATE: patch_state((root / STATE).read_text()),
             HELPER: patch_helper((root / HELPER).read_text()),
             EXPORT: one((root / EXPORT).read_text(), NOTICE_OLD, NOTICE_NEW),
             TEST: one((root / TEST).read_text(), TEST_OLD, TEST_NEW)}
    assert paths.keys() == SCOPE
    for p,s in paths.items():
        (root / p).write_text(s)
    print('OBHODUS_325_SOURCE PASS', len(paths))

def self_test():
    assert 'directRouteLogSequence.incrementAndGet()' in patch_state(STATE_OLD + FILTER_OLD)
    assert 'isDirectNameNotice' in patch_helper(' * direct routing decisions, lifecycle and recovery events are never sampled.\n' + HELPER_OLD)
    assert 'failures retained' in one(NOTICE_OLD, NOTICE_OLD, NOTICE_NEW)
    assert 'onlyExactDirectNameNoticesAreSampled' in one(TEST_OLD, TEST_OLD, TEST_NEW)
    print('OBHODUS_325_FIXTURE PASS')

def verify_tests(root):
    expected = {'onlyExactDirectNameNoticesAreSampled', 'directSamplingNoticeIsExplicitAndErrorsRemainExportable'}
    passed = set()
    for path in root.glob('TEST-*CompactJournalTest.xml'):
        for case in ET.parse(path).iter('testcase'):
            name = case.get('name', '').split('(')[0].split('[')[0]
            if name in expected:
                assert all(case.find(k) is None for k in ('failure','error','skipped')), case.attrib
                passed.add(name)
    assert passed == expected, expected - passed
    print('OBHODUS_325_JVM_TESTS PASS', sorted(passed))

if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('325 requires assertions')
    if sys.argv[1] == '--self-test':
        self_test()
    elif sys.argv[1] == '--verify-tests':
        verify_tests(Path(sys.argv[2]))
    else:
        apply(Path(sys.argv[1]))
