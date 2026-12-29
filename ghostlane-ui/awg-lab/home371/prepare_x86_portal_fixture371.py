#!/usr/bin/env python3
"""Observe actual Compose target frames in ephemeral x86 debug; no release logging."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/PortalArtwork371.kt'
s=p.read_text()
needle='    // Keep an Off target for the first 140ms'
assert s.count(needle)==1
s=s.replace('        session.record(current)','        println("UIProof371 observation=$current visible=$visible scale=${coroutineContext[MotionDurationScale]?.scaleFactor}")\n        session.record(current)',1)
p.write_text(s.replace(needle,'    LaunchedEffect(frame,phase,visible,blocked) { println("UIProof371 frame=$frame phase=$phase visible=$visible blocked=$blocked") }\n'+needle))
