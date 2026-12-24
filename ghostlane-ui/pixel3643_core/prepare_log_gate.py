#!/usr/bin/env python3
"""Gate only the duplicate raw-engine VERBOSE sink; never gate the journal or health callback."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ENGINE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt"
STATE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnState.kt"
ROUTING = "sharedUI/src/commonMain/kotlin/org/olcbox/app/data/model/RoutingSettings.kt"
ANCHOR = '                Log.v("olcrtc", LogScrubber.default.scrub(line))'
NEW = '                if (verboseDebugLogs) Log.v("olcrtc", LogScrubber.default.scrub(line))'

def callback(s):
    i = s.index('Log.v("olcrtc", LogScrubber.default.scrub(line))')
    a = s.rindex("            log = { msg ->", 0, i)
    b = s.index("\n            },", i)
    part = s[a:b] + "\n            }"
    assert part.count("addLog(") == 1 and part.count("handleRtcLine(") == 1
    return part.replace("            log = ", "", 1)

def apply(root):
    root = Path(root)
    p = root / ENGINE
    state = root / STATE
    oldstate = state.read_bytes()
    s = p.read_text()
    assert s.count(ANCHOR) == 1
    assert "val verboseDebugLogs: Boolean = false" in (root / ROUTING).read_text()
    assert "LogScrubber.default.scrub(msg)" in oldstate.decode()
    assert "RoutineRtcJournal.keep(" in oldstate.decode()
    t = s.replace(ANCHOR, NEW, 1)
    assert t.count("handleRtcLine(") == s.count("handleRtcLine(")
    assert t.count("addLog(") == s.count("addLog(")
    assert t.count("LogScrubber.default.scrub(line)") == s.count("LogScrubber.default.scrub(line)")
    assert callback(s).replace(ANCHOR.strip(), NEW.strip(), 1) == callback(t)
    p.write_text(t)
    assert state.read_bytes() == oldstate
    print("OBHODUS_LOG_DUPLICATE_SCOPE PASS")

FIXTURE = r"""object LogScrubber {
    var calls = 0
    val default = this
    fun scrub(line: String): String { calls++; return line.replace("DUMMY_SECRET", "<secret>") }
}
object Log {
    val lines = mutableListOf<String>()
    fun v(tag: String, line: String) { lines += line }
}
class Session(val verboseDebugLogs: Boolean) {
    val journal = mutableListOf<String>()
    val health = mutableListOf<String>()
    val requestedGeneration = 1L
    fun addLog(msg: String) { journal += msg }
    fun handleRtcLine(line: String) { health += line }
    fun handleRtcLine(line: String, expectedGeneration: Long) { health += line }
    val cb: (String) -> Unit = EXACT_CALLBACK
}
fun main() {
    val sample = listOf("ICE failed DUMMY_SECRET", "DNS failed: timeout", "direct udp to fixture.invalid:443",
        "peer connection state changed: connected")
    for (verbose in listOf(false, true)) {
        LogScrubber.calls = 0
        Log.lines.clear()
        val s = Session(verbose)
        sample.forEach(s.cb)
        check(s.journal == sample.map { "rtc: $it" })
        check(s.health == sample)
        val additional = if (UPDATED && !verbose) 0 else sample.size
        check(LogScrubber.calls == additional)
        check(Log.lines.size == additional)
        check(Log.lines.none { "DUMMY_SECRET" in it })
    }
    println(if (UPDATED) "OBHODUS_LOG_DUPLICATE_GATE PASS" else "OBHODUS_LOG_DUPLICATE_BEFORE_REPRODUCED")
}
"""
def exercise(root, updated):
    code = FIXTURE.replace("EXACT_CALLBACK", callback((root / ENGINE).read_text()))
    code = code.replace("UPDATED", str(updated).lower())
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        (d/"Test.kt").write_text(code)
        subprocess.run(["kotlinc", str(d/"Test.kt"), "-include-runtime", "-d", str(d/"test.jar")], check=True)
        subprocess.run(["java", "-jar", str(d/"test.jar")], check=True)

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    root=Path(sys.argv[1]).resolve()
    exercise(root,False)
    apply(root)
    exercise(root,True)
