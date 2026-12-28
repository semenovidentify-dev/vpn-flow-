#!/usr/bin/env python3
"""Home RC: add two explicit route controls; no service/native changes."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src"
c=root/"commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt"
s=c.read_text();start=s.index("private fun FlowHome(");end=s.index("private fun LegacyFlowHome(",start)
front,body,tail=s[:start],s[start:end],s[end:]
front=front.replace("import multiplatform_app.sharedui.generated.resources.Res","import multiplatform_app.sharedui.generated.resources.route_connected_363\nimport multiplatform_app.sharedui.generated.resources.route_connecting_363\nimport multiplatform_app.sharedui.generated.resources.route_reconnecting_363\nimport multiplatform_app.sharedui.generated.resources.route_stopping_363\nimport multiplatform_app.sharedui.generated.resources.route_failed_363\nimport multiplatform_app.sharedui.generated.resources.route_loading_363\nimport multiplatform_app.sharedui.generated.resources.route_profile_missing_363\nimport multiplatform_app.sharedui.generated.resources.route_server_missing_363\nimport multiplatform_app.sharedui.generated.resources.route_no_wifi_363\nimport multiplatform_app.sharedui.generated.resources.route_no_lte_363\nimport multiplatform_app.sharedui.generated.resources.route_wait_363\nimport multiplatform_app.sharedui.generated.resources.route_ready_363\nimport multiplatform_app.sharedui.generated.resources.route_disconnect_363\nimport multiplatform_app.sharedui.generated.resources.route_cancel_363\nimport multiplatform_app.sharedui.generated.resources.route_unblock_363\nimport multiplatform_app.sharedui.generated.resources.route_configure_363\nimport multiplatform_app.sharedui.generated.resources.Res",1)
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
    val largeText=LocalDensity.current.fontScale > 1.25f
    val scheme=MaterialTheme.colorScheme
    val shape=RoundedCornerShape(24.dp)
    val draw: @Composable (Boolean,Modifier)->Unit = { wifi,m ->
        val route=if(wifi)routes.wifi else routes.lte
        val configured=if(wifi)routes.wifiProfile==true else rtcConfigured
        val checking=wifi&&routes.wifiProfile==null
        val owned=route.phase!=ObhodusPhase.Disconnected
        val other=if(wifi)routes.lte else routes.wifi
        val switching=other.phase==ObhodusPhase.Stopping||other.phase==ObhodusPhase.Connecting||other.phase==ObhodusPhase.Reconnecting
        val subtitle=when(route.phase){
            ObhodusPhase.Connected->stringResource(Res.string.route_connected_363)
            ObhodusPhase.Connecting->stringResource(Res.string.route_connecting_363)
            ObhodusPhase.Reconnecting->stringResource(Res.string.route_reconnecting_363)
            ObhodusPhase.Stopping->stringResource(Res.string.route_stopping_363)
            ObhodusPhase.Failed->stringResource(Res.string.route_failed_363)
            else->when{
                checking->stringResource(Res.string.route_loading_363)
                !configured->stringResource(if(wifi)Res.string.route_profile_missing_363 else Res.string.route_server_missing_363)
                !route.available->stringResource(if(wifi)Res.string.route_no_wifi_363 else Res.string.route_no_lte_363)
                switching->stringResource(Res.string.route_wait_363)
                else->stringResource(Res.string.route_ready_363)
            }
        }
        val onClick=if(!owned&&!configured)if(wifi)routes.onConfigureWifi else onConfigureRtc else route.onAction
        val enabled=route.phase!=ObhodusPhase.Stopping&&!checking&&(owned||!configured||route.available&&!switching)
        val routeName=if(wifi)"Wi-Fi" else "LTE"
        val action=when(route.phase){
            ObhodusPhase.Connected,ObhodusPhase.Failed->stringResource(Res.string.route_disconnect_363)
            ObhodusPhase.Connecting,ObhodusPhase.Reconnecting->stringResource(Res.string.route_cancel_363)
            ObhodusPhase.Stopping->stringResource(Res.string.route_stopping_363)
            else->stringResource(if(configured)Res.string.route_unblock_363 else Res.string.route_configure_363)
        }
        // Only a verified active route, or a ready physical route with a profile,
        // receives the small lime accent. An idle/absent profile stays neutral.
        val accent=route.phase==ObhodusPhase.Connected || (!owned&&configured&&route.available&&!switching&&other.phase==ObhodusPhase.Disconnected)
        HomeRouteCard362(wifi,route.phase,routeName,subtitle,action,enabled,accent,largeText,onClick,m)
    }
    Column(Modifier.widthIn(max=440.dp).fillMaxWidth().padding(horizontal=2.dp)
        .clip(shape).background(scheme.surface.copy(alpha=.78f))
        .border(1.dp,scheme.outlineVariant.copy(alpha=.76f),shape)){
        draw(false,Modifier.fillMaxWidth())
        Box(Modifier.fillMaxWidth().padding(horizontal=16.dp).height(1.dp).background(scheme.outlineVariant.copy(alpha=.66f)))
        draw(true,Modifier.fillMaxWidth())
    }
}
@Composable
private fun HomeRouteCard362(wifi:Boolean,phase:ObhodusPhase,routeName:String,subtitle:String,action:String,enabled:Boolean,accent:Boolean,largeText:Boolean,onClick:()->Unit,modifier:Modifier){
    val scheme=MaterialTheme.colorScheme
    val tint=if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.70f)
    val iconColor=if(accent)ObhodusInk else tint
    // The full surface is one real clickable with ripple and one semantic
    // action. The chevron is a visual affordance, not a nested second button.
    Row(modifier.heightIn(min=78.dp)
        .clickable(enabled=enabled,role=Role.Button,onClickLabel=action,onClick=onClick)
        .semantics{contentDescription="$action $routeName";stateDescription=subtitle}
        .padding(horizontal=14.dp,vertical=12.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        Box(Modifier.size(42.dp).clip(RoundedCornerShape(14.dp))
            .background(if(accent)ObhodusLime else scheme.surfaceContainerHighest),
            contentAlignment=Alignment.Center){
            Canvas(Modifier.size(22.dp)){
                val stroke=2.dp.toPx()
                if(wifi){
                    for(k in 0..2){
                        val w=size.width*(.3f+.29f*k)
                        drawArc(iconColor,218f,104f,false,Offset((size.width-w)/2f,size.height*.68f-w/2f),
                            Size(w,w),style=Stroke(stroke,cap=StrokeCap.Round))
                    }
                    drawCircle(iconColor,stroke*.75f,Offset(size.width/2f,size.height*.75f))
                }else{
                    for(k in 0..3){
                        val x=size.width*(.17f+.22f*k)
                        drawLine(iconColor,Offset(x,size.height*.8f),Offset(x,size.height*(.65f-.15f*k)),stroke,StrokeCap.Round)
                    }
                }
            }
        }
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
            Text(routeName,style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Bold),color=tint)
            Text(subtitle,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
            if(largeText)Text(action,style=MaterialTheme.typography.labelLarge.copy(fontWeight=FontWeight.SemiBold),color=tint)
        }
        if(!largeText)Text(action,style=MaterialTheme.typography.labelLarge.copy(fontWeight=FontWeight.SemiBold),color=tint)
        Canvas(Modifier.size(16.dp)){
            val c=tint.copy(alpha=if(enabled).82f else .40f)
            val stroke=2.dp.toPx()
            val a=Offset(size.width*.35f,size.height*.22f)
            val b=Offset(size.width*.68f,size.height*.50f)
            val d=Offset(size.width*.35f,size.height*.78f)
            drawLine(c,a,b,stroke,StrokeCap.Round);drawLine(c,b,d,stroke,StrokeCap.Round)
        }
    }
}
'''
c.write_text(s)

# Localized strings; English fallback remains intact for other device locales.
for folder,values in {"values":["Connected","Connecting…","Reconnecting…","Disconnecting…","Connection lost","Loading…","No profile","No server","No Wi-Fi","No LTE","Please wait","Ready to connect","Disconnect","Cancel","Unblock","Set up"],"values-ru":["Подключено","Подключаем…","Восстанавливаем…","Отключаем…","Нет связи","Загрузка…","Нет профиля","Нет сервера","Нет Wi-Fi","Нет LTE","Подождите","Готово к запуску","Отключить","Отмена","Разблокировать","Настроить"],"values-zh":["已连接","正在连接…","正在重新连接…","正在断开…","连接中断","正在加载…","未添加配置","未选择服务器","无 Wi-Fi","无 LTE","请稍候","可以连接","断开连接","取消","解除限制","设置"],"values-fa":["متصل","در حال اتصال…","در حال اتصال مجدد…","در حال قطع اتصال…","اتصال قطع شد","در حال بارگیری…","بدون پیکربندی","بدون سرور","Wi-Fi در دسترس نیست","LTE در دسترس نیست","لطفاً صبر کنید","آماده اتصال","قطع اتصال","لغو","رفع محدودیت","تنظیم"]}.items():
 p=root/"commonMain/composeResources"/folder/"strings.xml"
 raw=p.read_text();assert raw.count("</resources>")==1
 labels=["connected","connecting","reconnecting","stopping","failed","loading","profile_missing","server_missing","no_wifi","no_lte","wait","ready","disconnect","cancel","unblock","configure"]
 for name,value in zip(labels,values):
  key="route_"+name+"_363"
  assert key not in raw
  raw=raw.replace("</resources>",f'    <string name="{key}">{value}</string>\n</resources>',1)
 p.write_text(raw)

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
