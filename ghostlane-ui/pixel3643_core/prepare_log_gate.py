#!/usr/bin/env python3
"""Verify existing duplicate raw-engine VERBOSE sink cleanup survived 342. Read-only."""
from pathlib import Path
import sys
ENGINE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/RustEngineSession.kt"
STATE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnState.kt"
ROUTING = "sharedUI/src/commonMain/kotlin/org/olcbox/app/data/model/RoutingSettings.kt"
def check(root):
    root = Path(root)
    state = (root / STATE).read_text()
    s = (root / ENGINE).read_text()
    assert "val verboseDebugLogs: Boolean = false" in (root / ROUTING).read_text()
    assert state.count("LogScrubber.default.scrub(msg)") == 1
    assert state.count("Log.d(TAG, safe)") == 1
    assert "RoutineRtcJournal.keep(" in state
    assert 'Log.v("olcrtc"' not in s
    lines = s.splitlines()
    callbacks = [i for i,line in enumerate(lines) if "handleRtcLine(" in line]
    assert callbacks
    for i in callbacks:
        print("RTC_CALLBACK_SOURCE", "\n".join(lines[max(0,i-5):i+2]))
    print("OBHODUS_LOG_DUPLICATE_ALREADY_REMOVED PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    check(Path(sys.argv[1]).resolve())
