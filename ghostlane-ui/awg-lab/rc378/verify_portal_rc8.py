#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt'
s=p.read_text()
assert 'LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)' in s
assert 'if(!ringMayAnimate37(actual,visible,reduce))return@LaunchedEffect' in s
assert 'while(isActive&&session.owns(token))' in s
assert 'MotionDurationScale' in s and 'session.hide()' in s
assert 'portalFinishDuration378(start)' in s and 'portalFinishAngle378(start,velocity,millis,value)' in s
assert 'session.pending378(token,RingPartialDegrees37,0f)' in s
assert 'if(plan.onMix>=1f){drawImage(on);return}' in s
assert 'if(plan.onMix>0f)drawImage(on,alpha=plan.onMix)' in s
assert 'clipPath(highlight){drawImage(glow,alpha=plan.highlightAlpha)}' in s
assert 'val wedge=remember{Path()}' in s and 'val highlight=remember{Path()}' in s
assert s.count('imageResource(Res.drawable.portal37_full_')==4 and s.count('imageResource(Res.drawable.portal37_frost_')==3
print('RC8_REAL_PORTAL_CANVAS_TRUTH_VISIBILITY_BLEND_SOURCE_PASS')
