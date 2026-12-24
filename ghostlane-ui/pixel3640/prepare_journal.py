#!/usr/bin/env python3
"""Sample only routine direct prefix and UDP pre-dial notices; keep every failure."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

BASE = "sharedUI/src/"
PKG = "kotlin/org/olcbox/app/"
STATE = BASE+"androidMain/"+PKG+"vpn/service/OlcboxVpnState.kt"
HELPER = BASE+"commonMain/"+PKG+"log/RoutineRtcJournal.kt"
EXPORT = BASE+"commonMain/"+PKG+"log/LogsExport.kt"
TEST = BASE+"commonTest/"+PKG+"log/CompactJournalTest.kt"

def one(s,a,b):
    assert s.count(a) == 1, (a[:100], s.count(a))
    return s.replace(a,b,1)

def apply(root):
    p = root/STATE
    s = p.read_text()
    s = one(s, "    private val directRouteLogSequence = AtomicLong()\n",
            "    private val directRouteLogSequence = AtomicLong()\n    private val directPrefixSequence340 = AtomicLong()\n    private val directUdpSequence340 = AtomicLong()\n")
    s = one(s, "            !RoutineRtcJournal.keep(directRouteLogSequence.incrementAndGet())) return\n",
            """            !RoutineRtcJournal.keep(directRouteLogSequence.incrementAndGet())) return
        // Actual Pixel trace shows high-volume exact pre-dial prefix and UDP notices.
        // Skip their redundant work before redaction, logcat and StateFlow copy.
        // Failure, timeout, DNS, ICE and lifecycle diagnostics remain untouched.
        if (RoutineRtcJournal.isDirectPrefixNotice340(msg) &&
            !RoutineRtcJournal.keep(directPrefixSequence340.incrementAndGet())) return
        if (RoutineRtcJournal.isDirectUdpNotice340(msg) &&
            !RoutineRtcJournal.keep(directUdpSequence340.incrementAndGet())) return
""")
    assert s.count("appendBoundedLog(it, safe, MAX_LOG_ENTRIES)") == 1
    assert s.count("LogScrubber.default.scrub(msg)") == 1
    assert s.count("Log.d(TAG, safe)") == 1
    p.write_text(s)
    p = root/HELPER
    s = p.read_text()
    anchor = "    // The first eight events stay intact. Thereafter retain one in four."
    s = one(s, anchor, r'''    private val directPrefix340 = Regex("""^rtc: [0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} direct to [^\s]+ \(prefix\)$""")
    private val directUdp340 = Regex("""^rtc: [0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} direct udp to [^\s]+$""")

    fun isDirectPrefixNotice340(line: String): Boolean =
        line.startsWith("rtc: ") && line.endsWith(" (prefix)") &&
            " direct to " in line && directPrefix340.matches(line)

    fun isDirectUdpNotice340(line: String): Boolean =
        line.startsWith("rtc: ") && " direct udp to " in line && directUdp340.matches(line)

''' + anchor)
    p.write_text(s)
    p = root/EXPORT
    old = '        appendLine("Direct name route notices sampled independently: first 8, then 1 in 4; failures retained")'
    p.write_text(one(p.read_text(), old, old+'\n        appendLine("Direct prefix and UDP notices sampled separately: first 8, then 1 in 4; failures retained")'))
    p = root/TEST
    old = "    @Test fun journalTitleAndSamplingNoticeAreExplicit() {"
    p.write_text(one(p.read_text(), old, """    @Test fun directPrefixAndUdpOnlySampleRoutine340() {
        val p = "rtc: 2026/12/24 10:00:00 "
        assertTrue(RoutineRtcJournal.isDirectPrefixNotice340(p + "direct to 100.64.0.8:443 (prefix)"))
        assertTrue(RoutineRtcJournal.isDirectUdpNotice340(p + "direct udp to 100.64.0.8:443"))
        assertTrue(RoutineRtcJournal.isDirectUdpNotice340(p + "direct udp to [2001:db8::1]:443"))
        for (msg in listOf(
            "direct to 100.64.0.8:443 failed: dial tcp 100.64.0.8:443: i/o timeout",
            "direct to 100.64.0.8:443 (prefix) failed",
            "direct udp to 100.64.0.8:443 failed",
            "DNS failed: timeout", "ICE failed", "Network lost",
            "direct to foo.invalid:443 (name)", "direct to 100.64.0.8:443 (ip)"
        )) {
            assertFalse(RoutineRtcJournal.isDirectPrefixNotice340(p + msg), msg)
            assertFalse(RoutineRtcJournal.isDirectUdpNotice340(p + msg), msg)
        }
    }

    @Test fun directPrefixAndUdpSamplingKeepsFailures340() {
        val failure = "rtc: 2026/12/24 10:00:00 direct to 100.64.0.8:443 failed: i/o timeout"
        val report = LogsExport.build(listOf(failure, failure), emptyList(), null)
        assertTrue(report.contains("Direct prefix and UDP notices sampled separately"))
        assertEquals(2, report.lines().count { "i/o timeout" in it })
        assertEquals(12, (1L..24L).count { RoutineRtcJournal.keep(it) })
    }

""" + old))
    print("OBHODUS_340_JOURNAL_SOURCE PASS")

if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
