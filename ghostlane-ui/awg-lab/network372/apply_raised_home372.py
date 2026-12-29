#!/usr/bin/env python3
"""Visual-only raised single-glass card overlay after final .11; no state/transport action changes."""
from pathlib import Path
import sys
here=Path(__file__).parent.resolve()
home=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
p=home/'HomeScreenContent.kt';old=p.read_text();s=old

def one(a,b,expected=1):
 global s
 assert s.count(a)==expected,(a[:120],s.count(a));s=s.replace(a,b)

one('import androidx.compose.ui.layout.Layout\n','import androidx.compose.ui.layout.Layout\nimport androidx.compose.ui.layout.AlignmentLine\nimport androidx.compose.ui.layout.HorizontalAlignmentLine\n')
# Alignment line passes the measured button center from inner layout to the outer art layout.
a=s.index('private fun FlowHome(');before=s.rfind('@Composable',0,a);assert before>=0
s=s[:before]+'''private val PrimaryCenterAlignment372=HorizontalAlignmentLine { first,second -> minOf(first,second) }

'''+s[before:]
# Modern adaptive surface only. Legacy/non-route Home remains as it was.
a=s.index('                    val panelShape=RoundedCornerShape(28.dp)',s.index('private fun FlowHome('))
b=s.index('                }) { measurables,constraints ->',a)
s=s[:a]+'''                    val panelShape=RoundedCornerShape(28.dp)
                    val darkGlass372=scheme.background.luminance()<.40f
                    val panelInk=if(darkGlass372)Color(0xFFF2F5F2) else Color(0xFF202C25)
                    val statusInk372=if(darkGlass372)Color(0xFFC9D2CD) else Color(0xFF35463D)
                    val glassBase372=if(darkGlass372)Color(0xFF202D31) else Color(0xFFF8FBF7)
                    val panelInset372=(artWidth*.055f).coerceIn(14.dp,24.dp)
                    Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=panelInset372).clip(panelShape)
                        .background(glassBase372.copy(alpha=.88f))) {
                        // Reuse .11's small, registered, preblurred bottom strip.
                        // Neither another image decode nor live blur is introduced.
                        PortalGlass371(portalFrame371,Modifier.fillMaxWidth().height(25.dp).align(Alignment.TopCenter))
                        Layout(modifier=Modifier.fillMaxWidth()
                            .background(Brush.verticalGradient(if(darkGlass372)listOf(
                                Color(0xFF28363B).copy(alpha=.72f),Color(0xFF202D31).copy(alpha=.94f)) else listOf(
                                Color.White.copy(alpha=.70f),Color(0xFFF8FBF7).copy(alpha=.94f))))
                            .border(1.dp,Brush.verticalGradient(if(darkGlass372)listOf(Color.White.copy(alpha=.36f),Color.White.copy(alpha=.12f))
                                else listOf(Color.White.copy(alpha=.96f),Color.White.copy(alpha=.55f))),panelShape)
                            .padding(16.dp),content={
                            val rtcConfigured=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
                            HomeRoutes362(routes,rtcConfigured,blocked,
                                onConfigureRtc=routes.onConfigureWifi,onRouteStart={},raisedGlass372=true)
                            val routeName372=when(adaptive369?.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->null}
                            val statusLine372=when {
                                failed->"Не удалось подключиться"+(routeName372?.let{" · $it"}?:"")
                                connected->panelTechnical371
                                adaptive369?.action==AdaptiveAction369.Configure->if(adaptive369?.route==AdaptiveRoute369.Wifi)"Нужен профиль Wi-Fi" else "Нужен сервер LTE"
                                else->technical+(routeName372?.let{" · $it"}?:"")
                            }
                            val statusHeight372=48.dp*maxOf(1f,LocalDensity.current.fontScale)
                            Row(Modifier.fillMaxWidth().heightIn(min=statusHeight372),verticalAlignment=Alignment.CenterVertically,
                                horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                                Box(Modifier.size(8.dp).clip(CircleShape)
                                    .background(if(connected)ObhodusLime else statusInk372.copy(alpha=.48f)))
                                Text(statusLine372,modifier=Modifier.weight(1f).heightIn(min=48.dp)
                                    .then(if(connected&&detailsAvailable371)Modifier.clickable(onClick={details=true})
                                        .semantics{contentDescription="Подробности"} else Modifier)
                                    .wrapContentHeight(Alignment.CenterVertically),
                                    style=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium),color=panelInk)
                                if(connected) Text(chrome.statusValue(),style=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium),
                                    color=statusInk372)
                                else if(detailsAvailable371) TextButton(onClick={details=true},
                                    contentPadding=androidx.compose.foundation.layout.PaddingValues(horizontal=4.dp),
                                    modifier=Modifier.heightIn(min=48.dp)) {
                                    Text(stringResource(Res.string.obhodus_pdf_details),color=panelInk,
                                        style=MaterialTheme.typography.labelLarge)
                                }
                            }
                        }) { cardChildren,cardConstraints ->
                            check(cardChildren.size==2)
                            val width=cardConstraints.maxWidth
                            val childConstraints=Constraints(minWidth=width,maxWidth=width)
                            val primary=cardChildren[0].measure(childConstraints)
                            val state=cardChildren[1].measure(childConstraints)
                            val gap=8.dp.roundToPx()
                            layout(width,primary.height+gap+state.height,
                                alignmentLines=mapOf(PrimaryCenterAlignment372 to primary.height/2)) {
                                primary.placeRelative(0,0)
                                state.placeRelative(0,primary.height+gap)
                            }
                        }
                    }
'''+s[b:]
# Existing art Fit and scroll survive. Measured primary line positions card, including a large font's real height.
one('''                    val geometry=lowerPanelGeometry369(viewport.roundToPx(),ideal,panel.height,0,25.dp.roundToPx())''','''                    val measuredCenter372=panel[PrimaryCenterAlignment372]
                    val primaryCenter372=if(measuredCenter372==AlignmentLine.Unspecified)panel.height/3 else measuredCenter372.coerceIn(0,panel.height)
                    val geometry=raisedHomeGeometry372(viewport.roundToPx(),ideal,panel.height,primaryCenter372,
                        25.dp.roundToPx(),padding.calculateTopPadding().roundToPx(),padding.calculateBottomPadding().roundToPx())''')
# Existing secondary layout retains old button semantics, tap guard and subtitle.
one('''private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit){''','''private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit,raisedGlass372:Boolean=false){''')
one('''    val tint=if(choice.active&&!blocked)ObhodusInk else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(choice.active&&!blocked)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    val shape=RoundedCornerShape(22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=64.dp).clip(shape).background(container)
        .border(1.dp,if(choice.active&&!blocked)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)''','''    val accent372=choice.active&&!blocked||(raisedGlass372&&enabled&&choice.action==AdaptiveAction369.Start)
    val tint=if(accent372)ObhodusInk else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(accent372)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    val shape=RoundedCornerShape(22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=64.dp).clip(shape).background(container)
        .border(1.dp,if(accent372)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)''')
one('''        if(subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active&&!blocked)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)''','''        if(!raisedGlass372&&subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active&&!blocked)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)''')
# Height alignment for multi-line status. Use existing dependency; add only if absent.
if 'import androidx.compose.foundation.layout.wrapContentHeight\n' not in s:
 one('import androidx.compose.foundation.layout.heightIn\n','import androidx.compose.foundation.layout.heightIn\nimport androidx.compose.foundation.layout.wrapContentHeight\n')
assert s.count('.rejectPrimaryDrags371(enabled)')==old.count('.rejectPrimaryDrags371(enabled)')==1
assert s.count('adaptiveDisplayPhase369(')==old.count('adaptiveDisplayPhase369(')
assert s.count('routes.wifi.onAction()')==old.count('routes.wifi.onAction()')
assert s.count('routes.onStopOwned()')==old.count('routes.onStopOwned()')
assert s.count('rememberPortalFrame371(phase,blocked)')==old.count('rememberPortalFrame371(phase,blocked)')
assert not (home/'RaisedHomeGeometry372.kt').exists()
(home/'RaisedHomeGeometry372.kt').write_bytes((here/'RaisedHomeGeometry372.kt').read_bytes())
p.write_text(s)
print('RAISED_HOME_372_MEASURED_CTA_OVERLAY_SOURCE_ONLY')
