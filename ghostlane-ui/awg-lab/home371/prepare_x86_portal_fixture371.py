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

main=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
ms=main.read_text()
a='            alpha=motion.homeAlpha'
assert ms.count(a)==1
ms=ms.replace(a,a+'\n            if(settingsMoving&&hidden in 0.05f..0.95f) android.util.Log.d("UIProof371Motion","home hidden=$hidden alpha=${motion.homeAlpha} blur=${motion.homeBlurPx}")')
a='            translationX=motion.translationPx'
assert ms.count(a)==1
ms=ms.replace(a,a+'\n            if(settingsMoving&&hidden in 0.05f..0.95f) android.util.Log.d("UIProof371Motion","sheet hidden=$hidden x=${motion.translationPx} width=${size.width} alpha=1.0 blur=0.0")')
main.write_text(ms)
