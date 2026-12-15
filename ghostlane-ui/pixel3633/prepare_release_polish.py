#!/usr/bin/env python3
"""Source-only 333 release polish, applied after ALL 332 app overlays.
No build, network operation or server change. Refuse mismatched anchors.
"""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent

def apply(root):
    root = Path(root).resolve()
    edits = json.loads((HERE / "release_edits.json").read_text())
    pending = {}
    for rel, changes in edits.items():
        path = root / rel
        text = path.read_text()
        # This must be the shipped 332 Android UI, not the pre-3568 template.
        if rel.endswith("/ObhodusArtwork.kt"):
            assert "rayVisibility" not in text and "rayAlpha" not in text
            assert "renderFailure(scope, if (kind == ObhodusMotionKind.Failure)" in text
        if rel.endswith("/OlcrtcDirectRules.kt"):
            assert "return buildString {" in text, "missing 3561 routing overlay"
        if rel.endswith("/OlcrtcDirectRulesTest.kt"):
            assert "defaultBypassTextMatchesOriginalListOrder" in text
        if rel.endswith("/RustEngineSession.kt"):
            assert "val rulesAt = SystemClock.elapsedRealtime()" in text
            assert text.count("OlcrtcDirectRules.forRouting(routingFor(upstream))") == 1
        for old, new in changes:
            assert text.count(old) == 1, (rel, old[:100], text.count(old))
            text = text.replace(old, new, 1)
        if rel.endswith("/ObhodusArtwork.kt"):
            assert all(x not in text for x in ("Error451", "errorDigits", "errorCaption", "errorAlpha"))
            assert "renderFailure(" in text
        if rel.endswith("/ObhodusMotion.kt"):
            assert "Error451" not in text
            assert "ObhodusMotionKind.Failure" in text
        if rel.endswith("/RustEngineSession.kt"):
            assert text.count("OlcrtcDirectRules.forRouting(routingFor(upstream))") == 1
        pending[path] = text
    # Stage in memory first: no partial edits if an anchor is missing.
    for path, text in pending.items():
        path.write_text(text)
        print("OBHODUS_333_RELEASE_POLISH", path.relative_to(root))
    print("OBHODUS_333_RELEASE_POLISH_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <fully prepared 332 app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
