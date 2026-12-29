#!/usr/bin/env python3
"""Actual x86-only observation of the real settings layer; no release logging."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
a='            alpha=motion.homeAlpha'
b='            translationX=motion.translationPx'
assert s.count(a)==s.count(b)==1
s=s.replace(a,a+'\n            if(settingsMoving&&hidden in 0.05f..0.95f) android.util.Log.d("UIProof371Motion","home hidden=$hidden alpha=${motion.homeAlpha} blur=${motion.homeBlurPx}")')
s=s.replace(b,b+'\n            if(settingsMoving&&hidden in 0.05f..0.95f) android.util.Log.d("UIProof371Motion","sheet hidden=$hidden x=${motion.translationPx} width=${size.width} alpha=${motion.sheetAlpha} blur=0.0 feather=${motion.featherPx}")')
p.write_text(s)
