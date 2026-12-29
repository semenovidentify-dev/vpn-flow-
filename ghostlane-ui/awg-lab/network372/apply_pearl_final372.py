#!/usr/bin/env python3
"""Final user-selected single pearl glass card, after raised-home372. Source only."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
p=root/'HomeScreenContent.kt';geo=root/'RaisedHomeGeometry372.kt';old=p.read_text();s=old

def one(a,b,expected=1):
 global s
 assert s.count(a)==expected,(a[:120],s.count(a));s=s.replace(a,b)

# Modern adaptive gear gets circular translucent backing, but the original
# actual 48dp target and callbacks stay outside the painted 40dp round surface.
one('''                    Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint = (if(routes==null)obhodusSettingsIconColor() else if(photoSky368.luminance()>=.20f)Color(0xFF25282D) else Color(0xFFE7E9ED)).let { if (gearPressed.value) it.copy(alpha = it.alpha * .75f) else it },
                        modifier = Modifier.size(24.dp))''','''                    if(routes!=null) {
                        val darkGear372=scheme.background.luminance()<.40f
                        val gearInk372=if(darkGear372)Color(0xFFE5EEE9) else Color(0xFF263C4A)
                        Box(Modifier.size(40.dp).clip(CircleShape)
                            .background(Brush.verticalGradient(if(darkGear372)listOf(
                                Color(0xFF354854).copy(alpha=.90f),Color(0xFF263C4A).copy(alpha=.82f)) else listOf(
                                Color.White.copy(alpha=.88f),Color(0xFFF6FAF4).copy(alpha=.70f))))
                            .border(1.dp,Color.White.copy(alpha=if(darkGear372).36f else .88f),CircleShape),contentAlignment=Alignment.Center) {
                            Icon(ObhodusPdfIcons.Settings,stringResource(Res.string.settings_title),
                                tint=gearInk372.copy(alpha=if(gearPressed.value).75f else 1f),modifier=Modifier.size(24.dp))
                        }
                    } else Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint=obhodusSettingsIconColor().let{if(gearPressed.value)it.copy(alpha=it.alpha*.75f)else it},modifier=Modifier.size(24.dp))''')
# Keep a translucent layer; the real state-specific grass provides a very
# subtle low-alpha tint instead of a separate fixed dark/green strip.
one('''val glassBase372=if(darkGlass372)Color(0xFF202D31) else Color(0xFFF8FBF7)''','''val glassBase372=if(darkGlass372)Color(0xFF202D31) else Color(0xFFF8FBF4)''')
one('''.background(glassBase372.copy(alpha=.88f)))''','''.background(glassBase372.copy(alpha=if(darkGlass372).88f else .76f)))''')
one('''Color.White.copy(alpha=.70f),Color(0xFFF8FBF7).copy(alpha=.94f))))''','''Color.White.copy(alpha=.62f),Color(0xFFF8FBF4).copy(alpha=.44f),photoSkyBottom368.copy(alpha=.09f))))''')
one('''else listOf(Color.White.copy(alpha=.96f),Color.White.copy(alpha=.55f))),panelShape)
                            .padding(16.dp),content={''','''else listOf(Color.White.copy(alpha=.98f),Color.White.copy(alpha=.78f))),panelShape)
                            .padding(start=16.dp,end=16.dp,top=15.dp,bottom=9.dp),content={''')
one('''.background(if(connected)ObhodusLime else statusInk372.copy(alpha=.48f)))''','''.background(if(connected)Color(if(darkGlass372)0xFFA8C991 else 0xFF91B779) else statusInk372.copy(alpha=.48f)))''')
# No-owner Failed choice remains a fresh Start and not a Stop: label it retry
# only in the selected presentation, without changing its action/owner logic.
if s.count('''        AdaptiveAction369.Start->"Разблокировать"''')==1:
 one('''        AdaptiveAction369.Start->"Разблокировать"''','''        AdaptiveAction369.Start->if(raisedGlass372&&choice.failed)"Повторить"else"Разблокировать"''')
else:
 assert 'AdaptiveAction369.Start->' in s and 'Повторить' in s
one('''    val tint=if(accent372)ObhodusInk else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)''','''    val tint=if(accent372){if(raisedGlass372)Color(0xFF35451E)else ObhodusInk} else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)''')
# Use the existing settings/main spacing scale consistently and keep concentric
# inner/outer corners: outer radius = action radius + equal 16dp inset.
one('''val panelShape=RoundedCornerShape(28.dp)''','''val panelShape=RoundedCornerShape(PearlHomeTokens372.CardRadiusDp.dp)''')
one('''val panelInset372=(artWidth*.055f).coerceIn(14.dp,24.dp)''','''val panelInset372=when {
                        artWidth>=PearlHomeTokens372.WideWidthDp.dp->PearlHomeTokens372.WideGutterDp.dp
                        artWidth<PearlHomeTokens372.CompactWidthDp.dp->PearlHomeTokens372.CompactGutterDp.dp
                        else->PearlHomeTokens372.SettingsGutterDp.dp
                    }''')
one('''.padding(start=16.dp,end=16.dp,top=15.dp,bottom=9.dp),content={''','''.padding(PearlHomeTokens372.InnerInsetDp.dp),content={''')
one('''val statusHeight372=48.dp*maxOf(1f,LocalDensity.current.fontScale)''','''val statusHeight372=PearlHomeTokens372.TouchDp.dp*maxOf(1f,LocalDensity.current.fontScale)
                            val statusStyle372=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium)''')
one('''horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                                Box(Modifier.size(8.dp).clip(CircleShape)''','''horizontalArrangement=Arrangement.spacedBy(PearlHomeTokens372.SmallGapDp.dp)) {
                                Box(Modifier.size(PearlHomeTokens372.DotDp.dp).clip(CircleShape)''')
one('''Text(statusLine372,modifier=Modifier.weight(1f).heightIn(min=48.dp)''','''Text(statusLine372,modifier=Modifier.weight(1f).alignByBaseline().heightIn(min=PearlHomeTokens372.TouchDp.dp)''')
one('''style=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium),color=panelInk)
                                if(connected) Text(chrome.statusValue(),style=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium),
                                    color=statusInk372)''','''style=statusStyle372,color=panelInk)
                                if(connected) Text(chrome.statusValue(),modifier=Modifier.alignByBaseline(),
                                    style=statusStyle372.copy(fontFeatureSettings="tnum"),color=statusInk372)''')
one('''modifier=Modifier.heightIn(min=48.dp)) {
                                    Text(stringResource(Res.string.obhodus_pdf_details),color=panelInk,''','''modifier=Modifier.heightIn(min=PearlHomeTokens372.TouchDp.dp)) {
                                    Text(stringResource(Res.string.obhodus_pdf_details),color=panelInk,''')
one('''val gap=8.dp.roundToPx()
                            layout(width,primary.height+gap+state.height,''','''val gap=PearlHomeTokens372.SmallGapDp.dp.roundToPx()
                            layout(width,primary.height+gap+state.height,''')
one('''Box(Modifier.size(if(routes!=null)48.dp else 56.dp).clickable(''','''Box(Modifier.size(if(routes!=null)PearlHomeTokens372.TouchDp.dp else 56.dp).clickable(''')
one('''Box(Modifier.size(40.dp).clip(CircleShape)''','''Box(Modifier.size(PearlHomeTokens372.GearVisualDp.dp).clip(CircleShape)''')
one('''val shape=RoundedCornerShape(22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=64.dp).clip(shape).background(container)''','''val shape=RoundedCornerShape(if(raisedGlass372)PearlHomeTokens372.ActionRadiusDp.dp else 22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=if(raisedGlass372)PearlHomeTokens372.PrimaryHeightDp.dp else 64.dp).clip(shape).background(container)''')
one('''}).padding(horizontal=14.dp,vertical=10.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
        Text(label,''','''}).padding(horizontal=if(raisedGlass372)PearlHomeTokens372.InnerInsetDp.dp else 14.dp,
            vertical=if(raisedGlass372)PearlHomeTokens372.SmallGapDp.dp else 10.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
        Text(label,''')
one('''.border(1.dp,Color.White.copy(alpha=if(darkGear372).36f else .88f),CircleShape)''',
    '''.border(PearlHomeTokens372.OutlineDp.dp,Color.White.copy(alpha=if(darkGear372).36f else .88f),CircleShape)''')
one('''.border(1.dp,Brush.verticalGradient(if(darkGlass372)listOf(''',
    '''.border(PearlHomeTokens372.OutlineDp.dp,Brush.verticalGradient(if(darkGlass372)listOf(''')
one('''.border(1.dp,if(accent372)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)''',
    '''.border(if(raisedGlass372)PearlHomeTokens372.OutlineDp.dp else 1.dp,if(accent372)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)''')
# No new action, icon inside CTA or owner logic. Original actual setting click
# target and drag guard, portal proven phase and status under button all preserved.
assert s.count('onClick = callbacks.onSettingsClick')==old.count('onClick = callbacks.onSettingsClick')
assert s.count('.rejectPrimaryDrags371(enabled)')==old.count('.rejectPrimaryDrags371(enabled)')==1
assert s.count('routes.wifi.onAction()')==old.count('routes.wifi.onAction()') and s.count('routes.onStopOwned()')==old.count('routes.onStopOwned()')
assert s.count('rememberPortalFrame371(phase,blocked)')==old.count('rememberPortalFrame371(phase,blocked)')
body=s[s.index('private fun HomeRoutes362('):]
assert 'Icon(' not in body.split('        Text(label',1)[0]
g=geo.read_text();anchor='* .79f'
# exact expression uses no whitespace
assert g.count('*.79f')==1;g=g.replace('*.79f','*.785f').replace('~79%', '~78.5%')
assert not (root/'PearlHomeTokens372.kt').exists()
(root/'PearlHomeTokens372.kt').write_bytes((Path(__file__).parent/'PearlHomeTokens372.kt').read_bytes())
p.write_text(s);geo.write_text(g)
print('FINAL_PEARL_372_USER_CARD_AND_GEAR_SOURCE_ONLY')
