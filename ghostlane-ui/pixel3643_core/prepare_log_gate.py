#!/usr/bin/env python3
"""Verify the earlier duplicate raw-engine VERBOSE sink cleanup survived 342. Read-only."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ENGINE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt"
STATE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnState.kt"
ROUTING = "sharedUI/src/commonMain/kotlin/org/olcbox/app/data/model/RoutingSettings.kt"
def callback(s):
    # Effective apply_polish has already removed upstream's duplicate Log.v.
    a = s.index("            log = { msg ->")
    b = s.index("\n            },", a)
    part = s[a:b] + "\n            }"
    assert part.count("addLog(") == 1 and part.count("handleRtcLine(") == 1
    assert "Log.v(" not in part and "LogScrubber." not in part
    return part.replace("            log = ", "", 1)

def check(root):
    root = Path(root)
    state = (root / STATE).read_text()
    assert "val verboseDebugLogs: Boolean = false" in (root / ROUTING).read_text()
    assert state.count("LogScrubber.default.scrub(msg)") == 1
    assert state.count("Log.d(TAG, safe)") == 1
    assert "RoutineRtcJournal.keep(" in state
    callback((root / ENGINE).read_text())
    print("OBHODUS_LOG_DUPLICATE_ALREADY_REMOVED PASS")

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
        val additional = 0
        check(LogScrubber.calls == additional)
        check(Log.lines.size == additional)
        check(Log.lines.none { "DUMMY_SECRET" in it })
    }
    println("OBHODUS_LOG_CALLBACK_JOURNAL_HEALTH PASS")
}
"""
def exercise(root):
    code = FIXTURE.replace("EXACT_CALLBACK", callback((root / ENGINE).read_text()))
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        (d/"Test.kt").write_text(code)
        subprocess.run(["kotlinc", str(d/"Test.kt"), "-include-runtime", "-d", str(d/"test.jar")], check=True)
        subprocess.run(["java", "-jar", str(d/"test.jar")], check=True)

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    root=Path(sys.argv[1]).resolve()
    check(root)
    exercise(root)
