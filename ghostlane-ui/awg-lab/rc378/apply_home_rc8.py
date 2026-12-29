#!/usr/bin/env python3
"""RC8 only home presentation: remove duration UI/tick, center status, use
approved lime for actionable setup and finite paint-only press tone."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
p=c/'HomeScreenContent.kt';screen=c/'HomeScreen.kt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new,n=1):
 assert s.count(old)==n,(old[:90],s.count(old))
 return s.replace(old,new)
before={str(x.relative_to(root)):sha(x) for x in (p,screen)}
s=screen.read_text()
s=swap(s,'''    val homeVisible = LocalFlowHomeVisible.current
    LaunchedEffect(state.isVpnConnected, connectedSince, lifecycle, flowDashboard, homeVisible) {''','''    val homeVisible = LocalFlowHomeVisible.current
    val directAdaptiveNoTimer378=flowDashboard&&showAppSettingsButton&&LocalHomeRoutes362.current!=null
    LaunchedEffect(state.isVpnConnected, connectedSince, lifecycle, flowDashboard, homeVisible, directAdaptiveNoTimer378) {''')
s=swap(s,'''        if (!state.isVpnConnected || (flowDashboard && !homeVisible)) return@LaunchedEffect''','''        if (!homeDurationTick378(state.isVpnConnected,flowDashboard,homeVisible,directAdaptiveNoTimer378)) return@LaunchedEffect''')
screen.write_text(s)
s=p.read_text()
s=swap(s,'import androidx.compose.ui.draw.drawWithCache','import androidx.compose.ui.draw.drawWithCache\nimport androidx.compose.ui.draw.drawBehind\nimport androidx.compose.foundation.LocalIndication')
s=swap(s,'''@Composable
private fun SessionTime37(tick:()->String, elapsed:()->Long?, modifier:Modifier,
                          style:androidx.compose.ui.text.TextStyle, color:Color) {
    // Read the existing lifecycle-aware tick only in this small composable.
    // The fallback value is intentionally not displayed during a status race.
    tick()
    val duration = elapsed() ?: return
    Text(org.olcbox.app.ui.features.home.components.formatSessionDuration(duration),
        modifier=modifier, style=style, color=color, softWrap=false)
}

''','')
s=swap(s,'''                            val statusHeight372=PearlHomeTokens372.TouchDp.dp*maxOf(1f,LocalDensity.current.fontScale)
                            val statusStyle372=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium)
                            Row(Modifier.fillMaxWidth().heightIn(min=statusHeight372),verticalAlignment=Alignment.CenterVertically,
                                horizontalArrangement=Arrangement.spacedBy(PearlHomeTokens372.SmallGapDp.dp)) {
                                Box(Modifier.size(PearlHomeTokens372.DotDp.dp).clip(CircleShape)
                                    .background(if(connected)Color(if(darkGlass372)0xFFA8C991 else 0xFF91B779) else statusInk372.copy(alpha=.48f)))
                                Text(statusLine372,modifier=Modifier.weight(1f).alignByBaseline().heightIn(min=PearlHomeTokens372.TouchDp.dp)
                                    .then(if(connected&&detailsAvailable371)Modifier.clickable(onClick={details=true})
                                        .semantics{contentDescription="Подробности"} else Modifier)
                                    .wrapContentHeight(Alignment.CenterVertically),
                                    style=statusStyle372,color=panelInk)
                                if(connected) SessionTime37(chrome.statusValue, routes.elapsed37, Modifier.alignByBaseline(),
                                    statusStyle372.copy(fontFeatureSettings="tnum"),statusInk372)
                                else if(detailsAvailable371) TextButton(onClick={details=true},''',
'''                            val statusHeight372=homeStatusHeight378(PearlHomeTokens372.TouchDp.toFloat(),LocalDensity.current.fontScale).dp
                            val statusStyle372=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium)
                            val detailsLabel378=stringResource(Res.string.obhodus_pdf_details)
                            // Center the status group; a long/error label can wrap
                            // inside its available width without shrinking the tap
                            // target or moving the low primary action off-screen.
                            Row(Modifier.fillMaxWidth().heightIn(min=statusHeight372),verticalAlignment=Alignment.CenterVertically,
                                horizontalArrangement=Arrangement.spacedBy(PearlHomeTokens372.SmallGapDp.dp,Alignment.CenterHorizontally)) {
                                Box(Modifier.size(PearlHomeTokens372.DotDp.dp).clip(CircleShape)
                                    .background(if(connected)Color(if(darkGlass372)0xFFA8C991 else 0xFF91B779) else statusInk372.copy(alpha=.48f)))
                                Text(statusLine372,modifier=Modifier.weight(1f,fill=false).heightIn(min=PearlHomeTokens372.TouchDp.dp)
                                    .then(if(connected&&detailsAvailable371)Modifier.clickable(
                                        onClickLabel=detailsLabel378,role=Role.Button,onClick={details=true}) else Modifier)
                                    .wrapContentHeight(Alignment.CenterVertically),
                                    style=statusStyle372,color=panelInk,textAlign=TextAlign.Center)
                                if(!connected&&detailsAvailable371) TextButton(onClick={details=true},''')
s=swap(s,'''                val gearInteraction = remember { MutableInteractionSource() }
                val gearPressed = gearInteraction.collectIsPressedAsState()''','''                val gearInteraction = remember { MutableInteractionSource() }
                val gearPressed = gearInteraction.collectIsPressedAsState()
                val gearTone378=animateFloatAsState(
                    targetValue=if(routes!=null&&gearPressed.value).75f else 1f,
                    animationSpec=tween(homePressDuration378(gearPressed.value),easing=FastOutSlowInEasing),
                    label="home-gear-press-tone")''')
s=swap(s,'''                                tint=gearInk372.copy(alpha=if(gearPressed.value).75f else 1f),modifier=Modifier.size(24.dp))''','''                                tint=gearInk372,modifier=Modifier.size(24.dp).graphicsLayer { alpha=gearTone378.value })''')
s=swap(s,'''    // Same globally confirmed choice drives CTA, timer, artwork and state.''','''    // Same globally confirmed choice drives CTA, artwork and status.''')
s=swap(s,'''    val accent372=choice.active&&!blocked||(raisedGlass372&&enabled&&choice.action==AdaptiveAction369.Start)''','''    val accent372=homeCtaAccent378(raisedGlass372,enabled,choice,setupMode376)''')
s=swap(s,'''    val shape=RoundedCornerShape(if(raisedGlass372)PearlHomeTokens372.ActionRadiusDp.dp else 22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=if(raisedGlass372)PearlHomeTokens372.PrimaryHeightDp.dp else 64.dp).clip(shape).background(container)''','''    val shape=RoundedCornerShape(if(raisedGlass372)PearlHomeTokens372.ActionRadiusDp.dp else 22.dp)
    val pressInteraction378=remember { MutableInteractionSource() }
    val pressed378 by pressInteraction378.collectIsPressedAsState()
    val pressTone378=animateFloatAsState(
        targetValue=if(raisedGlass372&&enabled&&pressed378)1f else 0f,
        animationSpec=tween(homePressDuration378(pressed378),easing=FastOutSlowInEasing),
        label="home-primary-press-tone")
    val buttonIndication378=if(raisedGlass372)null else LocalIndication.current
    Column(Modifier.fillMaxWidth().heightIn(min=if(raisedGlass372)PearlHomeTokens372.PrimaryHeightDp.dp else 64.dp).clip(shape)
        .drawBehind {
            drawRect(androidx.compose.ui.graphics.lerp(container,tint,homePressTone378(enabled,pressTone378.value)))
        }''')
s=swap(s,'''        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,onClick={''','''        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,
            interactionSource=pressInteraction378,indication=buttonIndication378,onClick={''')
p.write_text(s)
added=c/'HomePresentation378.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,screen,added)}
receipt={'base':'9849dab2fd5446bb28f532b8f060ac595964c9d7','before':before,'after':after,'version':'37.0.0-rc.8','versionCode':101008}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC8_HOME_STATUS_TIMER_CTA_PRESS_EXACT_ANCHORS_APPLIED')
