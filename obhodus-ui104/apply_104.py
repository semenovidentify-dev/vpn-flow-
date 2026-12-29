#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,sys
ROOT=Path(__file__).resolve().parent
BASE='626d64dfd961f2c84c6f558a38d7c05441ba8f73'
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
A=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def swap(s,old,new):
 assert s.count(old)==1,(old[:90],s.count(old))
 return s.replace(old,new)
def wifi_message_patch(s):
 old='message=if(ok)"Ключ Wi-Fi сохранён" else "Не удалось сохранить ключ. Проверьте файл AmneziaWG с одним сервером."'
 new='message=if(ok)"" else "Не удалось сохранить ключ. Проверьте файл AmneziaWG с одним сервером."'
 assert 'val detail = if (!canEdit) "Отключите VPN, чтобы изменить ключ Wi-Fi." else message' in s
 assert 'if (detail.isNotEmpty()) Text(detail, modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 14.dp)' in s
 result=swap(s,old,new)
 assert 'Ключ Wi-Fi сохранён' not in result and result.replace(new,old)==s
 return result
def main():
 target=Path(sys.argv[1]);out=Path(sys.argv[2])
 before={C/'HomeScreenContent.kt':'866ebe35860f6dac9a00ea16d54ffc53f134203bb566e3520fd60ac6205d429b',
 C/'CtaPolicy103.kt':'7efa487381aea240f04acd5687e1b5ce04a3c5bc9313115d26fc20369dd27e8a',
 C/'FullPortal37.kt':'662da91d087ef1377f89b4921618d4d312a644787caac27e5a4f789a6ce02b4c',
 A/'HomeRoutesAndroid362.kt':'800d88d5d699b0f16643619330e02aab25c3879f1aaca87cdd59537d28126485',
 A/'AwgSettingsCardLab.kt':'b7b444f93c6826e2f37f3e26be33696e303e4d8e75e000804210a410e98c93da',
 Path('androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'):'05d324a5c131af42f13c40fac3c84b84e7e608c54ad73e429af3effb0b08a7b3'}
 for f,h in before.items():assert sha(target/f)==h,(str(f),sha(target/f),h)
 p=target/A/'AwgSettingsCardLab.kt';s=p.read_text();p.write_text(wifi_message_patch(s))
 assert 'details()' in p.read_text() and 'configured == null -> "Проверяем…"' in p.read_text() and 'configured -> "Настроено"' in p.read_text()
 p=target/A/'HomeRoutesAndroid362.kt';s=p.read_text()
 s=swap(s,'    var stopRequest102 by remember { mutableLongStateOf(0L) }',
        '    var stopRequest102 by remember { mutableLongStateOf(0L) }\n    var stopOriginActive104 by remember { mutableStateOf<Boolean?>(null) }')
 s=swap(s,'''    LaunchedEffect(stopRequest102,terminalStop102){
        if(stopRequest102!=0L&&terminalStop102)stopRequest102=0L
    }''','''    val rawStopping104=globalPhase102==ObhodusPhase.Stopping||wifiPhase102==ObhodusPhase.Stopping||ltePhase102==ObhodusPhase.Stopping
    LaunchedEffect(stopRequest102,terminalStop102,rawStopping104){
        if(terminalStop102){
            androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot{
                stopRequest102=0L;stopOriginActive104=null
            }
        }else if(stopRequest102==0L&&!rawStopping104)stopOriginActive104=null
    }''')
 s=swap(s,'''        profile,onConfigureWifi,{
            if(stopRequest102==0L&&AdaptiveRouteControl369.stop(context))
                stopRequest102=android.os.SystemClock.elapsedRealtimeNanos().coerceAtLeast(1L)
        },presentationPhase102,systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37''','''        profile,onConfigureWifi,{wasActive->
            if(stopRequest102==0L&&AdaptiveRouteControl369.stop(context)){
                // Keep only the presentation origin; never change service state.
                androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot{
                    stopOriginActive104=wasActive
                    stopRequest102=android.os.SystemClock.elapsedRealtimeNanos().coerceAtLeast(1L)
                }
            }
        },presentationPhase102,systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37,stopOriginActive104''')
 p.write_text(s)
 p=target/C/'HomeScreenContent.kt';s=p.read_text()
 s=swap(s,'''val onStopOwned:()->Unit,val servicePhase:ObhodusPhase,val systemManaged:Boolean,val elapsed37:()->Long? = {null})''',
        '''val onStopOwned:(Boolean)->Unit,val servicePhase:ObhodusPhase,val systemManaged:Boolean,val elapsed37:()->Long? = {null},val stopOriginActive104:Boolean?=null)''')
 s=swap(s,'''    val border103=if(presentation103.tone==CtaTone103.Neutral)scheme.outlineVariant.copy(alpha=.52f)else container103.value''','''    var previousActive104 by remember{mutableStateOf(false)}
    androidx.compose.runtime.SideEffect{
        if(choice.active)previousActive104=true
        else if(!stopping103)previousActive104=false
    }
    val borderTone104=ctaBorderTone104(presentation103.tone,raisedGlass372,choice.active,stopping103,
        routes.stopOriginActive104,previousActive104,blocked,routes.systemManaged)
    val targetBorder104=when(borderTone104){
        BorderTone104.LimePrimary->ObhodusLime
        BorderTone104.MutedLimeOutline->Color(CtaOutlineLimeArgb104)
        BorderTone104.NeutralSecondary->Color(CtaOutlineNeutralArgb104)
        BorderTone104.NeutralDisabled->scheme.outlineVariant.copy(alpha=.52f)
    }
    // Same exact outline target while an active Stop is requested/settling.
    // On terminal, outline and fill share the existing finite 160ms easing.
    val border104=animateColorAsState(targetBorder104,
        animationSpec=tween(ctaSurfaceDuration103(raisedGlass372,presentation103.tone),easing=FastOutSlowInEasing),
        label="home-primary-outline-tone")''')
 s=swap(s,'''else 1.dp,border103,shape)''','''else 1.dp,border104.value,shape)''')
 s=swap(s,'''AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()''','''AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned(choice.active)''')
 p.write_text(s)
 shutil.copyfile(ROOT/'CtaOutline104.kt',target/C/'CtaOutline104.kt')
 # Confirm real CTA semantics, exact unchanged material, actual stop guard,
 # original proportions and non-placeholder details layout.
 h=s[s.index('private fun HomeRoutes362('):]
 assert h.count('ctaSurfaceDuration103(raisedGlass372,presentation103.tone)')==2
 assert 'CtaTone103.LightSecondary->Color(CtaSecondaryArgb103)' in h
 assert 'BorderTone104.MutedLimeOutline->Color(CtaOutlineLimeArgb104)' in h
 assert 'AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned(choice.active)' in h
 assert '.clickable(enabled=enabled,role=Role.Button' in h and '.rejectPrimaryDrags371(enabled)' in h
 assert 'if(raisedGlass372)PearlHomeTokens372.OutlineDp.dp else 1.dp,border104.value,shape' in h
 assert 'Modifier.drawWithContent{}.clearAndSetSemantics{}' in h
 assert sha(target/C/'FullPortal37.kt')==before[C/'FullPortal37.kt']
 assert sha(target/Path('androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'))==before[Path('androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml')]
 changed=[C/'HomeScreenContent.kt',C/'CtaOutline104.kt',A/'HomeRoutesAndroid362.kt',A/'AwgSettingsCardLab.kt']
 receipt={'schema':1,'base':BASE,'version':'1.0.4','version_code':101013,'before':{str(k):v for k,v in before.items()},
   'after':{str(k):sha(target/k) for k in changed},'wifi_success_message_removed':True,'wifi_errors_and_active_warning_retained':True,
   'outline_lime_argb':'FF98B63C','outline_neutral_argb':'FFD6DDD8','surface_and_outline_duration_ms':160,
   'outline_width_and_shape_unchanged':True,'accepted_stop_origin_ui_only':True,'host_outline_cases':992,'scope':'Wi-Fi redundant success removal and CTA outline only'}
 out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
 print('OBHODUS104_EXACT_WIFI_SUCCESS_COLLAPSE_AND_CONNECTED_STOP_OUTLINE_SOURCE_PASS')
if __name__=='__main__':main()
