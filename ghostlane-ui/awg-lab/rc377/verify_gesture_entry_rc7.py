#!/usr/bin/env python3
"""Real restored entry-point contract (not a new device/emulator test)."""
from pathlib import Path
import sys
r=Path(sys.argv[1])/'sharedUI/src'
p=r/'androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
a=s.index('val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)')
b=s.index('if (!isAppSettingsOpen || settingsMoving)',a)
g=s[a:b]
assert g.index('SettingsOpenGesture369.eligible(')<g.index('down.consume()')
assert 'settingsIntent377(' in g and 'settingsChildVerticalClaim377(' in g and 'PointerEventPass.Final' in g
assert 'settingsCommit377(' in g and 'settingsHidden377(start.hidden' in g
assert 'finishPull(open,0f,opening&&committed)' in g and 'start.fallbackOpen' in g
assert 'settingsMotionJob?.cancel()' in s and 'SettingsPullStart377(start,fallback,if(takeover)travel else slop)' in s
assert 'onAppSettingsClick = {' in s and 'settleSettings(true,allowRetarget377=true)' in s
assert 'allowRetarget377=settingsRootAllowsSwipe370' in s
h=(r/'commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt').read_text()
assert '.rejectPrimaryDrags371(enabled)' in h and '.clickable(enabled=enabled,role=Role.Button,onClickLabel=label' in h
guard=(r/'commonMain/kotlin/org/olcbox/app/ui/features/home/PrimaryTapGuard371.kt').read_text()
assert 'PointerEventPass.Initial' in guard and 'if(rejected&&(horizontal||!change.pressed))' in guard
print('RC7_REAL_ROOT_POINTER_ENTRY_SYSTEM_EDGE_CTA_GUARD_SOURCE_PASS')
