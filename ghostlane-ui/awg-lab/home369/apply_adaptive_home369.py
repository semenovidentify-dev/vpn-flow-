#!/usr/bin/env python3
"""Apply after all .8 home overlays. Source only; fail closed on changed anchors."""
from pathlib import Path
import sys
root=Path(sys.argv[1]); here=Path(__file__).parent
common=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
android=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app'
def edit(s,a,b):
 if s.count(a)!=1: raise ValueError(f'anchor expected once, got {s.count(a)}: {a[:100]}')
 return s.replace(a,b,1)
p=common/'HomeScreenContent.kt'; s=p.read_text()
s=edit(s,'val wifiProfile:Boolean?,val onConfigureWifi:()->Unit)','val wifiProfile:Boolean?,val onConfigureWifi:()->Unit,val onStopOwned:()->Unit)')
# Both photo and fallback paths use a single control, including existing non-route VPN fallback.
assert s.count('HomeRoutes362(routes,rtcConfigured,')==2
s=s.replace('HomeRoutes362(routes,rtcConfigured,','HomeRoutes362(routes,rtcConfigured,phase,blocked,')
import re
s,n=re.subn(r'\n\s*if\(awg==null && routes\.lte\.phase==ObhodusPhase\.Disconnected && \(connected\|\|busy\)\)\n\s*TextButton\(onClick=onPrimaryAction\) \{ Text\(displayLabel\) \}', '',s); assert n==2
start=s.index('@Composable\nprivate fun HomeRoutes362(')
assert s[start:].count('private fun HomeRouteCard362(')==1
s=s[:start]+'''@Composable
private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,global:ObhodusPhase,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit){
    // Snapshot already comes from one physical upstream selection in Android.
    val effective=when {
        routes.wifi.available&&!routes.lte.available->AdaptiveRoute369.Wifi
        routes.lte.available&&!routes.wifi.available->AdaptiveRoute369.Lte
        else->null
    }
    val choice=adaptiveChoice369(routes.wifi.phase,routes.lte.phase,global,effective,routes.wifiProfile,rtcConfigured)
    val routeName=when(choice.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->""}
    val label=if(blocked)"Управляется системой"else when(choice.action){
        AdaptiveAction369.Start->"Разблокировать $routeName"
        AdaptiveAction369.Stop->"Отключить"
        AdaptiveAction369.Cancel->"Отмена"
        AdaptiveAction369.Configure->"Настроить $routeName"
        AdaptiveAction369.Wait->if(global==ObhodusPhase.Stopping||routes.wifi.phase==ObhodusPhase.Stopping||routes.lte.phase==ObhodusPhase.Stopping)"Отключаем…"else"Проверяем настройки…"
        AdaptiveAction369.NoNetwork->"Нет доступной сети"
    }
    val subtitle=when {
        choice.failed->"Не удалось подключиться"+(if(routeName.isNotEmpty())" · $routeName"else"")
        choice.active->"Подключено"+(if(routeName.isNotEmpty())" · $routeName"else"")
        choice.action==AdaptiveAction369.Cancel->"Подключаем…"+(if(routeName.isNotEmpty())" · $routeName"else"")
        choice.action==AdaptiveAction369.Configure->if(choice.route==AdaptiveRoute369.Wifi)"Нужен профиль AmneziaWG"else"Нужен сервер LTE"
        choice.action==AdaptiveAction369.NoNetwork->"Подключитесь к доступной сети Wi-Fi или LTE"
        else->""
    }
    val enabled=!blocked&&choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
    val scheme=MaterialTheme.colorScheme
    val tint=if(choice.active)ObhodusInk else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(choice.active)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    val shape=RoundedCornerShape(22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=64.dp).clip(shape).background(container)
        .border(1.dp,if(choice.active)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)
        .semantics{contentDescription=label;stateDescription=subtitle}
        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,onClick={
            when(choice.action){
                AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()
                AdaptiveAction369.Start->{onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()}
                AdaptiveAction369.Configure->if(choice.route==AdaptiveRoute369.Wifi)routes.onConfigureWifi()else onConfigureRtc()
                else->Unit
            }
        }).padding(horizontal=14.dp,vertical=10.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
        Text(label,style=MaterialTheme.typography.titleLarge.copy(fontWeight=FontWeight.Bold),color=tint,textAlign=TextAlign.Center)
        if(subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)
    }
}
'''
p.write_text(s)
(common/'AdaptiveHome369.kt').write_bytes((here/'AdaptiveHome369.kt').read_bytes())
p=android/'vpn/service/engine/AwgControlLab.kt';s=p.read_text()
s=edit(s,'fun correctPhysicalNetwork(context:Context,wifi:Boolean):Boolean{','fun effectivePhysicalNetwork369(context:Context):Boolean?{')
start=s.index('fun effectivePhysicalNetwork369');end=s.index(' val state=mutable.asStateFlow()',start)
f=s[start:end].replace('return false','return null')
f=edit(f,'''return if(wifi)caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)&&
    caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)
  else caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR)''','''return when {
   caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)&&caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)->true
   caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR)->false
   else->null
  }''')
s=s[:start]+f+' fun correctPhysicalNetwork(context:Context,wifi:Boolean)=effectivePhysicalNetwork369(context)==wifi\n'+s[end:]
s=edit(s,'fun request(context:Context,action:String):Boolean{','const val ADAPTIVE_HOME_369="org.olcbox.app.internal.ADAPTIVE_HOME_369"\n fun request(context:Context,action:String,adaptiveToken:Long=0L):Boolean{')
s=edit(s,'this.action=action\n','this.action=action\n    if(adaptiveToken!=0L)putExtra(ADAPTIVE_HOME_369,adaptiveToken)\n')
p.write_text(s)
p=android/'vpn/service/OlcboxVpnService.kt';s=p.read_text()
anchor='''        if(awgCommand||rtcLteCommand){
            val network=findActiveUpstreamNetwork()'''
s=edit(s,anchor,'''        if(awgCommand||rtcLteCommand){
            // Revalidate the adaptive click on the main service lifecycle. The
            // old transport-specific tiles keep their existing explicit path.
            if(adaptiveToken369!=0L&&
                (startOptionsJob?.isActive==true||shouldRestartForStartCommand())){
                addLog("Adaptive transport start ignored: session or start already owned")
                org.olcbox.app.vpn.service.engine.AdaptiveRouteControl369.release(adaptiveToken369)
                return START_NOT_STICKY
            }
            val network=findActiveUpstreamNetwork()''')
s=edit(s,'        if(awgCommand||rtcLteCommand){\n            // Revalidate', '        val adaptiveToken369=startIntent.getLongExtra(org.olcbox.app.vpn.service.engine.AwgControlLab.ADAPTIVE_HOME_369,0L)\n        if(awgCommand||rtcLteCommand){\n            // Revalidate')
s=edit(s,'                addLog("Explicit transport start rejected: network, ownership or consent")','                org.olcbox.app.vpn.service.engine.AdaptiveRouteControl369.release(adaptiveToken369)\n                addLog("Explicit transport start rejected: network, ownership or consent")')
s=edit(s,'        return if(awgCommand||rtcLteCommand)START_NOT_STICKY else START_REDELIVER_INTENT','        if(adaptiveToken369!=0L)startOptionsJob?.invokeOnCompletion{org.olcbox.app.vpn.service.engine.AdaptiveRouteControl369.release(adaptiveToken369)}\n        return if(awgCommand||rtcLteCommand)START_NOT_STICKY else START_REDELIVER_INTENT')
p.write_text(s)
p=android/'ui/activities/HomeRoutesAndroid362.kt' ;s=p.read_text()
s=edit(s,'import org.olcbox.app.ui.features.home.HomeRoute362','import org.olcbox.app.vpn.service.engine.AdaptiveRouteControl369\nimport org.olcbox.app.vpn.service.engine.AdaptiveNetworkObserver369\nimport org.olcbox.app.ui.features.home.HomeRoute362')
s=edit(s,'import androidx.compose.ui.platform.LocalContext','import androidx.compose.ui.platform.LocalContext\nimport androidx.lifecycle.Lifecycle\nimport androidx.lifecycle.LifecycleEventObserver\nimport androidx.lifecycle.compose.LocalLifecycleOwner\nimport androidx.lifecycle.compose.collectAsStateWithLifecycle')
s=s.replace('.collectAsState()','.collectAsStateWithLifecycle()')
s=edit(s,'    DisposableEffect(context){','    val lifecycle=LocalLifecycleOwner.current.lifecycle\n    DisposableEffect(context,lifecycle){')
a=s.index('        val cm=context.getSystemService',s.index('    DisposableEffect(context,lifecycle)'))
b=s.index('    fun message(',a)
s=s[:a]+'''        val monitor=AdaptiveNetworkObserver369(context){
            val selected=AwgControlLab.effectivePhysicalNetwork369(context)
            val next=(selected==false) to (selected==true)
            if(networks!=next)networks=next
        }
        fun startObserving()=monitor.start()
        fun stopObserving()=monitor.stop()
        val observer=LifecycleEventObserver{_,event->
            when(event){Lifecycle.Event.ON_START->startObserving();Lifecycle.Event.ON_STOP,Lifecycle.Event.ON_DESTROY->stopObserving();else->Unit}
        }
        lifecycle.addObserver(observer)
        if(lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED))startObserving()
        onDispose { lifecycle.removeObserver(observer);stopObserving() }
    }
'''+s[b:]
s=edit(s,'if(!AwgControlLab.request(context,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE))','if(!AdaptiveRouteControl369.start(context,wifi))')
a=s.index('        val current=if(wifi)');b=s.index('        if(!AwgControlLab.correctPhysicalNetwork',a)
s=s[:a]+'''        // A displayed start never toggles a newly acquired owned session off.
        if(!AdaptiveRouteControl369.canStart(context,wifi)){message("Сеть или состояние подключения изменились");return}
'''+s[b:]
s=edit(s,'profile,onConfigureWifi\n','profile,onConfigureWifi,{AdaptiveRouteControl369.stop(context)}\n')
p.write_text(s)
(android/'vpn/service/engine/AdaptiveRouteControl369.kt').write_bytes((here/'AdaptiveRouteControl369.kt').read_bytes())
(android/'vpn/service/engine/AdaptiveNetworkObserver369.kt').write_bytes((here/'AdaptiveNetworkObserver369.kt').read_bytes())
print('ADAPTIVE_HOME_369_APPLIED')
