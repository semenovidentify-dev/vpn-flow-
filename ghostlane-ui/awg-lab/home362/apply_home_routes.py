#!/usr/bin/env python3
"""Home RC: add two explicit route controls; no service/native changes."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src"
c=root/"commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt"
s=c.read_text();start=s.index("private fun FlowHome(");end=s.index("private fun LegacyFlowHome(",start)
front,body,tail=s[:start],s[start:end],s[end:]
def edit(old,new):
 global body
 assert body.count(old)==1,(old,body.count(old))
 body=body.replace(old,new,1)
edit("    val awg=LocalAwgHomeControlLab.current","    val awg=LocalAwgHomeControlLab.current\n    val routes=LocalHomeRoutes362.current")
edit("                FlowPowerButton(displayLabel, busy, connected, !blocked, onClick = onPrimaryAction)",'''                if(routes==null) FlowPowerButton(displayLabel, busy, connected, !blocked, onClick = onPrimaryAction)
                else {
                    val rtcConfigured=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
                    HomeRoutes362(routes,rtcConfigured,
                        onConfigureRtc=if(locations.isEmpty()) callbacks.onAddClick else callbacks.onSettingsClick)
                    // A legacy non-LTE connection or a standalone YouTube bridge may
                    // exist. It retains its original stop action, never mislabelled LTE.
                    if(awg==null && routes.lte.phase==ObhodusPhase.Disconnected && (connected||busy))
                        TextButton(onClick=onPrimaryAction) { Text(displayLabel) }
                }''')
edit("enabled = !blocked, onClickLabel = displayLabel, role = Role.Button, onClick = onPrimaryAction)",'''enabled = !blocked && routes==null, onClickLabel = displayLabel, role = Role.Button, onClick = onPrimaryAction)''')
s=front+body+tail
s+='''
internal data class HomeRoute362(val phase:ObhodusPhase,val available:Boolean,val onAction:()->Unit)
internal data class HomeRoutesState362(val lte:HomeRoute362,val wifi:HomeRoute362,val wifiProfile:Boolean?,val onConfigureWifi:()->Unit)
internal val LocalHomeRoutes362=compositionLocalOf<HomeRoutesState362?>{null}

@Composable
private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,onConfigureRtc:()->Unit){
    val wide=LocalDensity.current.fontScale <= 1.25f
    val draw: @Composable (Boolean,Modifier)->Unit = { wifi,m ->
        val route=if(wifi)routes.wifi else routes.lte
        val configured=if(wifi)routes.wifiProfile==true else rtcConfigured
        val checking=wifi&&routes.wifiProfile==null
        val owned=route.phase!=ObhodusPhase.Disconnected
        val other=if(wifi)routes.lte else routes.wifi
        val switching=other.phase==ObhodusPhase.Stopping||other.phase==ObhodusPhase.Connecting||other.phase==ObhodusPhase.Reconnecting
        val subtitle=when(route.phase){
            ObhodusPhase.Connected->"Подключено"
            ObhodusPhase.Connecting->"Подключаем…"
            ObhodusPhase.Reconnecting->"Восстановление…"
            ObhodusPhase.Stopping->"Отключаем…"
            ObhodusPhase.Failed->"Нет связи"
            else->when{
                checking->"Загрузка…"
                !configured->if(wifi)"Добавить профиль" else "Выбрать сервер"
                !route.available->if(wifi)"Нет Wi-Fi" else "Нет LTE"
                else->"Разблокировать"
            }
        }
        val onClick=if(!owned&&!configured)if(wifi)routes.onConfigureWifi else onConfigureRtc else route.onAction
        val enabled=route.phase!=ObhodusPhase.Stopping&&!checking&&(owned||!configured||route.available&&!switching)
        HomeRouteCard362(wifi,route.phase,subtitle,enabled,onClick,m)
    }
    if(wide) Row(Modifier.fillMaxWidth().widthIn(max=440.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)){
        draw(false,Modifier.weight(1f));draw(true,Modifier.weight(1f))
    }else Column(Modifier.fillMaxWidth().widthIn(max=440.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
        draw(false,Modifier.fillMaxWidth());draw(true,Modifier.fillMaxWidth())
    }
}
@Composable
private fun HomeRouteCard362(wifi:Boolean,phase:ObhodusPhase,subtitle:String,enabled:Boolean,onClick:()->Unit,modifier:Modifier){
    val scheme=MaterialTheme.colorScheme
    val shape=RoundedCornerShape(24.dp)
    val active=phase==ObhodusPhase.Connected
    val tint=if(active)ObhodusInk else scheme.onSurface
    val fill=if(active)ObhodusLime else scheme.surface.copy(alpha=.78f)
    val edge=if(active)ObhodusLime else scheme.outlineVariant.copy(alpha=.72f)
    val action=when(phase){
        ObhodusPhase.Connected->"Отключить"
        ObhodusPhase.Connecting,ObhodusPhase.Reconnecting->"Отмена"
        ObhodusPhase.Failed->"Отключить"
        else->subtitle
    }
    Column(modifier.heightIn(min=112.dp).clip(shape).background(fill).border(1.dp,edge,shape)
        .clickable(enabled=enabled,role=Role.Button,onClickLabel=action,onClick=onClick)
        .semantics{stateDescription=subtitle},horizontalAlignment=Alignment.CenterHorizontally,
        verticalArrangement=Arrangement.Center){
        Canvas(Modifier.size(24.dp)){
            val stroke=2.dp.toPx()
            val c=tint.copy(alpha=if(enabled)1f else .5f)
            if(wifi){
                for(k in 0..2){
                    val w=size.width*(.3f+.29f*k)
                    drawArc(c,218f,104f,false,Offset((size.width-w)/2f,size.height*.68f-w/2f),
                        Size(w,w),style=Stroke(stroke,cap=StrokeCap.Round))
                }
                drawCircle(c,stroke*.75f,Offset(size.width/2f,size.height*.75f))
            }else{
                for(k in 0..3){
                    val x=size.width*(.17f+.22f*k)
                    drawLine(c,Offset(x,size.height*.8f),Offset(x,size.height*(.65f-.15f*k)),stroke,StrokeCap.Round)
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Text(if(wifi)"Wi-Fi" else "LTE",style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Bold),color=tint)
        Text(subtitle,modifier=Modifier.padding(horizontal=6.dp),textAlign=TextAlign.Center,
            style=MaterialTheme.typography.bodySmall,color=tint.copy(alpha=if(enabled).82f else .52f))
    }
}
'''
c.write_text(s)
a=root/"androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
s=a.read_text()
old="    CompositionLocalProvider(\n        org.olcbox.app.ui.features.home.LocalAwgHomeControlLab provides awgHomeLab,"
assert s.count(old)==1
s=s.replace(old,'''    val routes362=rememberHomeRoutes362 {
        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        settleSettings(true)
    }
    CompositionLocalProvider(
        org.olcbox.app.ui.features.home.LocalHomeRoutes362 provides routes362,
        org.olcbox.app.ui.features.home.LocalAwgHomeControlLab provides awgHomeLab,''',1)
a.write_text(s)
print("AWG_EXPLICIT_HOME_TWO_ROUTE_CONTROLS_APPLIED")
