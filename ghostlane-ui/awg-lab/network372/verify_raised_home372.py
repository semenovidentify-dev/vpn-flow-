#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home';s=(root/'HomeScreenContent.kt').read_text();g=(root/'RaisedHomeGeometry372.kt').read_text()
a=s[s.index('val panelShape=RoundedCornerShape(',s.index('private fun FlowHome(')):s.index('        } else {\n        BoxWithConstraints',s.index('private fun FlowHome('))]
checks={
 'single modern glass card with CTA first':a.count('HomeRoutes362(')==1 and a.index('HomeRoutes362(')<a.index('Text(statusLine372'),
 'status and timer below primary measurement':a.index('primary.placeRelative(0,0)')<a.index('state.placeRelative(0,primary.height+gap)') and 'chrome.statusValue()' in a,
 'no duplicate subtitle in modern CTA':'if(!raisedGlass372&&subtitle.isNotEmpty())' in s,
 'actual primary alignment line':'alignmentLines=mapOf(PrimaryCenterAlignment372 to primary.height/2)' in a and 'panel[PrimaryCenterAlignment372]' in a,
 'relative center at 79 percent and measured insets':('(viewport+top+bottom)*.79f' in g or '(viewport+top+bottom)*.785f' in g) and 'padding.calculateTopPadding().roundToPx(),padding.calculateBottomPadding().roundToPx()' in a,
 'minimum protected artwork and overflow scroll':'minimumArt=(idealArt*.76f)' in g and 'maxOf(viewport,y+panel)' in g and '.verticalScroll(scrollState)' in s,
 'light milk glass and true dark theme override':('Color(0xFFF8FBF7)' in a or 'Color(0xFFF8FBF4)' in a) and 'Color(0xFF202D31)' in a and 'scheme.background.luminance()<.40f' in a,
 'contrast and local existing blur only':'Color(0xFF202C25)' in a and 'PortalGlass371(portalFrame371' in a and 'BlurEffect' not in a,
 'thin border and adaptive card width':(('border(1.dp,Brush.verticalGradient' in a and '(artWidth*.055f).coerceIn(14.dp,24.dp)' in a) or ('PearlHomeTokens372.OutlineDp.dp' in a and 'PearlHomeTokens372.WideGutterDp.dp' in a)),
 'accent action while active state independent':'accent372=choice.active&&!blocked||(raisedGlass372&&enabled&&choice.action==AdaptiveAction369.Start)' in s and 'if(accent372)ObhodusLime' in s,
 'truth phase retained':'adaptiveDisplayPhase369(adaptive369,routes.servicePhase,routes.wifi.phase,routes.lte.phase)' in s and 'rememberPortalFrame371(phase,blocked)' in s,
 'button disabled while Wait and no network':'choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork' in s,
 'gesture guard retained':s.count('.rejectPrimaryDrags371(enabled)')==1,
 'touch targets and error detail retained':(('heightIn(min=64.dp)' in s and 'heightIn(min=48.dp)' in a) or ('PearlHomeTokens372.PrimaryHeightDp.dp' in s and 'PearlHomeTokens372.TouchDp.dp' in a)) and 'details=true' in a,
 'large-font reserve below button':('48.dp*maxOf(1f,LocalDensity.current.fontScale)' in a or 'PearlHomeTokens372.TouchDp.dp*maxOf(1f,LocalDensity.current.fontScale)' in a),
 'no pre-start portal animation in modern CTA':'onConfigureRtc=routes.onConfigureWifi,onRouteStart={},raisedGlass372=true' in a,
}
for label,ok in checks.items(): assert ok,label;print('PASS',label)
print(f'RAISED_HOME_372_SOURCE_GATES_PASS {len(checks)} compile=HOLD')
