#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
s=(root/'HomeScreenContent.kt').read_text();g=(root/'RaisedHomeGeometry372.kt').read_text()
a=s[s.index('val panelShape=RoundedCornerShape(',s.index('private fun FlowHome(')):s.index('        } else {\n        BoxWithConstraints',s.index('private fun FlowHome('))]
b=s[s.index('private fun HomeRoutes362('):];tokens=(root/'PearlHomeTokens372.kt').read_text()
checks={
 'user-confirmed one-card CTA-first layout':a.count('HomeRoutes362(')==1 and a.index('HomeRoutes362(')<a.index('Text(statusLine372'),
 'CTA label exactly dark olive':'if(raisedGlass372)Color(0xFF35451E)' in b,
 'no power/icon inside CTA': 'Icon(' not in b.split('        Text(label',1)[0],
 'pearlescent white/green tint not navy light palette':'Color(0xFFF8FBF4)' in a and 'if(darkGlass372).88f else .76f' in a and 'photoSkyBottom368.copy(alpha=.09f)' in a,
 'existing local preblur and exact clip':'PortalGlass371(portalFrame371,Modifier.fillMaxWidth().height(25.dp)' in a and '.clip(panelShape)' in a and 'BlurEffect' not in a,
 'crisp thin white border':'border(PearlHomeTokens372.OutlineDp.dp,Brush.verticalGradient' in a and 'Color.White.copy(alpha=.98f),Color.White.copy(alpha=.78f)' in a,
 'muted green active dot':'0xFF91B779' in a and 'if(connected)Color(' in a,
 'round pearl gear and charcoal glyph':'Modifier.size(PearlHomeTokens372.GearVisualDp.dp).clip(CircleShape)' in s and 'Color(0xFF263C4A)' in s and 'Color(0xFFE5EEE9)' in s and 'tint=gearInk372.copy' in s and 'Modifier.size(if(routes!=null)PearlHomeTokens372.TouchDp.dp else 56.dp).clickable' in s,
 'exact measured relative chosen placement':'(viewport+top+bottom)*.785f' in g and 'primary.height/2' in a and 'panel[PrimaryCenterAlignment372]' in a,
 'status and timer below, no duplicate visual subtitle':'state.placeRelative(0,primary.height+gap)' in a and 'chrome.statusValue()' in a and 'if(!raisedGlass372&&subtitle.isNotEmpty())' in b,
 'failure/status reserve and detail targets':'PearlHomeTokens372.TouchDp.dp*maxOf(1f,LocalDensity.current.fontScale)' in a and 'heightIn(min=PearlHomeTokens372.TouchDp.dp)' in a and 'details=true' in a,
 'no-owner Retry does not become Stop':'if(raisedGlass372&&choice.failed)"Повторить"else"Разблокировать"' in b and 'AdaptiveAction369.Start->{onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()}' in b,
 'held/owned failure actions still Stop/Cancel':'AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()' in b,
 'connecting/stopping disabled truth and drag guard':'choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork' in b and '.rejectPrimaryDrags371(enabled)' in b,
 'actual phase/portal no press animation':'adaptiveDisplayPhase369(adaptive369,routes.servicePhase,routes.wifi.phase,routes.lte.phase)' in s and 'rememberPortalFrame371(phase,blocked)' in s and 'onRouteStart={},raisedGlass372=true' in a,
 'system spacing and concentric corners':'CardRadiusDp=ActionRadiusDp+InnerInsetDp' in tokens and 'InnerInsetDp=16' in tokens and 'ActionRadiusDp=16' in tokens and 'padding(PearlHomeTokens372.InnerInsetDp.dp)' in a,
 'equal text baseline and tabular digits':a.count('alignByBaseline()')==2 and 'fontFeatureSettings="tnum"' in a and 'style=statusStyle372' in a,
 'font/compact scroll no hidden art':'minimumArt=(idealArt*.76f)' in g and 'maxOf(viewport,y+panel)' in g and '.verticalScroll(scrollState)' in s,
}
for label,ok in checks.items(): assert ok,label;print('PASS',label)
print(f'FINAL_PEARL_372_SOURCE_GATES_PASS {len(checks)} compile=HOLD')
