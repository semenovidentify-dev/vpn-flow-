#!/usr/bin/env python3
from pathlib import Path
import sys
r=Path(sys.argv[1])/'sharedUI/src'
home=r/'commonMain/kotlin/org/olcbox/app/ui/features/home'
s=(home/'HomeScreenContent.kt').read_text();screen=(home/'HomeScreen.kt').read_text()
assert 'SessionTime37(' not in s
i=s.index('val statusLine372=when');j=s.index('}) { cardChildren',i);status=s[i:j]
assert 'chrome.statusValue' not in status and 'routes.elapsed37' not in status
assert 'Alignment.CenterHorizontally' in status and 'textAlign=TextAlign.Center' in status
assert 'Подробности' not in status or 'TextButton' in status
assert 'onClickLabel=detailsLabel378' in status and 'if(!connected&&detailsAvailable371) TextButton' in status
assert 'homeDurationTick378(state.isVpnConnected,flowDashboard,homeVisible,directAdaptiveNoTimer378)' in screen
assert 'viewModel.trafficSessionIs(connectedSince)' in screen
assert 'directAdaptiveNoTimer378=flowDashboard&&showAppSettingsButton&&LocalHomeRoutes362.current!=null' in screen
assert 'homeCtaAccent378(raisedGlass372,enabled,choice,setupMode376)' in s
assert 'if(accent372)ObhodusLime' in s and 'Color(0xFF35451E)' in s
assert 'Color(0xFFD7FF3E)' in (home.parent.parent/'theme'/'ObhodusColors.kt').read_text()
assert 'homePressTone378(enabled,pressTone378.value)' in s and '.drawBehind {' in s
assert 'interactionSource=pressInteraction378,indication=buttonIndication378' in s
assert '.rejectPrimaryDrags371(enabled)' in s and 'routes.onConfigureWifi()' in s
svc=(r/'androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnState.kt').read_text()
assert 'fun elapsed37()' in svc and 'SessionClock37()' in svc
print('RC8_REAL_HOME_TIMER_TICK_STATUS_CTA_PRESS_DIAGNOSTICS_SOURCE_PASS')
