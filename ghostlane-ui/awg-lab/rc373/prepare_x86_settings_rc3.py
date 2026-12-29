#!/usr/bin/env python3
"""Preserve original actual x86-only observation and report RC3 full-layer effect."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
old='alpha=${motion.sheetAlpha} blur=0.0 feather=${motion.featherPx}'
new='alpha=${motion.sheetAlpha} blur=${motion.contentBlurPx} feather=${motion.featherPx}'
assert s.count(old)==1
s=s.replace(old,new)
anchor='            alpha=motion.sheetAlpha'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\n            if(!settingsMoving) android.util.Log.d("UIProof371Motion","sheet-rest hidden=$hidden alpha=${motion.sheetAlpha} blur=${motion.contentBlurPx} feather=${motion.featherPx}")')
p.write_text(s)
