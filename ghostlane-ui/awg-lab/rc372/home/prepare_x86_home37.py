#!/usr/bin/env python3
"""Ephemeral x86-only observation of the real continuous draw state. Run after old fixture preparation."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt';s=p.read_text()
def replace(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
replace('    private var epoch=0L','    private var epoch=0L\n    private var lastBin37=-1\n    private var visible37=false')
replace('        pulse=1f\n        return ++epoch','        pulse=1f\n        visible37=visible\n        lastBin37=(observation.angle/15f).toInt()\n        println("UIProofRC2 mode=$mode visible=$visible reduce=$reduce angle=${observation.angle}")\n        return ++epoch')
replace('            observation=RingObservation37(observation.mode,value.coerceIn(0f,ceiling))','''            observation=RingObservation37(observation.mode,value.coerceIn(0f,ceiling))
            val bin=(observation.angle/15f).toInt()
            if(bin!=lastBin37){lastBin37=bin;println("UIProofRC2 angle mode=${observation.mode} visible=$visible37 value=${observation.angle}")}''')
p.write_text(s)
