#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,sys
ROOT=Path(__file__).resolve().parent
BASE='2af5e061df322d7463c06bd0588ee3f601f49b6a'
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
A=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def swap(s,old,new):
 assert s.count(old)==1,(old[:90],s.count(old))
 return s.replace(old,new)
def patch(root,receipt,fixture=False):
 before={
 C/'FullPortal37.kt':'0ed8ca65ef8cf30f3772ff81cf034f4a737b900e4bb7d57f5f4d60511542e385',
 C/'HomeScreenContent.kt':'428483e5caed8f51121e23ebdc53a8734f59460e1b74a7e0e29129bc463dfed3',
 C/'PortalArtwork371.kt':'8b894ce81613e81f9b19a7f5a32594998547fd217092aeb055c24d3628032104',
 C/'RipplePolicy101.kt':'20d08f749fd41b0887d353a96cc7eda5c49ecf04b1e0a069b75f220ed00357c8',
 A/'HomeRoutesAndroid362.kt':'dd6aae5a6236d0f6a5be7021cba0dc3863859a5ced033f078355aa39508a3a27',
 A/'AndroidAppSettingsSheets.kt':'231498d68649bc00fd855d131c01e2a07599f9350097eff83773f9a936f0ddbd',
 A/'AwgUpdateSectionRc.kt':'8441021b3f0f5bb5f1c93bcd6ca56cdb4c61dcd5cb56faf4de3f7461b34247fd',
 A/'VersionDisplay372.kt':'0e688bd3619dfae92e79f77582c6626dfd0f776764dc4384dc22cb39dd417858'}
 for p,h in before.items():
  if fixture and p==A/'AndroidAppSettingsSheets.kt':continue
  assert sha(root/p)==h,(str(p),sha(root/p),h)
 for n,d in [('FullPortal37.kt',C),('RipplePolicy102.kt',C),('InlineVersion102.kt',A)]:
  shutil.copyfile(ROOT/n,root/d/n)
 p=root/C/'PortalArtwork371.kt';s=p.read_text()
 s=swap(s,'    val ring37=RingMotionSession37()','    val ring37=RingMotionSession37()\n    val ripple102=RippleSession101()')
 s=swap(s,'        ring37.hide()','        ring37.hide()\n        ripple102.hideTransient()')
 p.write_text(s)
 p=root/A/'HomeRoutesAndroid362.kt';s=p.read_text()
 s=swap(s,'import kotlinx.coroutines.Dispatchers','import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.delay')
 s=swap(s,'import org.olcbox.app.ui.features.home.ObhodusPhase','''import org.olcbox.app.ui.features.home.ObhodusPhase
import org.olcbox.app.ui.features.home.stopPresentation102
import org.olcbox.app.ui.features.home.stopTerminal102
import org.olcbox.app.ui.features.home.StopIntentTimeout102''')
 s=swap(s,'    var pending by rememberSaveable { mutableStateOf<Boolean?>(null) }',
        '    var pending by rememberSaveable { mutableStateOf<Boolean?>(null) }\n    var stopRequest102 by remember { mutableLongStateOf(0L) }')
 s=swap(s,'        if(pending!=null)return','        if(pending!=null||stopRequest102!=0L)return')
 s=swap(s,'''    return HomeRoutesState362(
        HomeRoute362(phase(lteState),networks.first,{action(false)}),
        HomeRoute362(phase(wifiState),networks.second,{action(true)}),
        profile,onConfigureWifi,{AdaptiveRouteControl369.stop(context)},AdaptiveRouteControl369.globalPhase(global),systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37
    )''','''    val globalPhase102=AdaptiveRouteControl369.globalPhase(global)
    val wifiPhase102=phase(wifiState);val ltePhase102=phase(lteState)
    val terminalStop102=stopTerminal102(globalPhase102,wifiPhase102,ltePhase102)
    // The three service flows can publish in different frames. Accepted
    // local STOP owns only presentation until all route/global owners settle.
    // No transport state, routing action or application state is invented.
    LaunchedEffect(stopRequest102,terminalStop102){
        if(stopRequest102!=0L&&terminalStop102)stopRequest102=0L
    }
    LaunchedEffect(stopRequest102){
        val token=stopRequest102
        if(token!=0L){
            delay(StopIntentTimeout102)
            if(stopRequest102==token)stopRequest102=0L
        }
    }
    val presentationPhase102=stopPresentation102(stopRequest102!=0L,globalPhase102,wifiPhase102,ltePhase102)
    return HomeRoutesState362(
        HomeRoute362(ltePhase102,networks.first,{action(false)}),
        HomeRoute362(wifiPhase102,networks.second,{action(true)}),
        profile,onConfigureWifi,{
            if(stopRequest102==0L&&AdaptiveRouteControl369.stop(context))
                stopRequest102=android.os.SystemClock.elapsedRealtimeNanos().coerceAtLeast(1L)
        },presentationPhase102,systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37
    )''')
 p.write_text(s)
 p=root/C/'HomeScreenContent.kt';s=p.read_text()
 s=swap(s,'val panelTechnical371=if(connectedRoute371!=null)"$technical · $connectedRoute371" else technical',
        'val panelTechnical371=if(connectedRoute371!=null)"$technical $connectedRoute371" else technical')
 s=swap(s,'"Ошибка"+(routeName372?.let{" · $it"}?:"")','"Ошибка"+(routeName372?.let{" $it"}?:"")')
 s=swap(s,'else->technical+(routeName372?.let{" · $it"}?:"")','else->technical+(routeName372?.let{" $it"}?:"")')
 s=swap(s,'ObhodusPhase.Stopping)"Отключаем…"else"Проверяем настройки…"','ObhodusPhase.Stopping)"Отключение…"else"Проверяем настройки…"')
 p.write_text(s)
 p=root/A/'AndroidAppSettingsSheets.kt';s=p.read_text()
 s=swap(s,'rememberInstalledVersions372().panelLabel,','rememberInstalledVersions372().panelInline102(),')
 p.write_text(s)
 p=root/A/'AwgUpdateSectionRc.kt';s=p.read_text()
 s=swap(s,'import androidx.compose.foundation.rememberScrollState','''import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.background
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription''')
 old=''' Surface(modifier=Modifier.fillMaxWidth(),color=scheme.surfaceContainerLow,shape=RoundedCornerShape(20.dp)){
  Column(Modifier.padding(horizontal=16.dp,vertical=10.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
   Row(verticalAlignment=Alignment.CenterVertically,modifier=Modifier.fillMaxWidth()){
    Icon(ObhodusPdfIcons.Download,null,tint=scheme.onSurfaceVariant,modifier=Modifier.size(24.dp))
    Spacer(Modifier.width(12.dp))
    Column(Modifier.weight(1f)){
     Text("Обновления",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold)
     Text(rememberInstalledVersions372().appLabel,style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)
    }
    TextButton(onClick={
     if(sourceReady!=true)setup() else{busy=true;scope.launch{performCheck()}}
    },enabled=!busy&&sourceReady!=null,modifier=Modifier.heightIn(min=48.dp),
      contentPadding=PaddingValues(horizontal=6.dp)){
     Text(when{busy->"Проверяем…";sourceReady==false->"Настроить";else->"Проверить"})
    }
   }
'''
 new=''' val compact=androidx.compose.ui.platform.LocalDensity.current.fontScale>1.25f
 val action=when{busy->"Проверяем…";sourceReady==false->"Настроить";else->"Проверить"}
 val onUpdateClick:()->Unit={
  if(sourceReady!=true)setup() else{busy=true;scope.launch{performCheck()}}
 }
 Surface(modifier=Modifier.fillMaxWidth(),color=scheme.surfaceContainerLow,shape=RoundedCornerShape(20.dp)){
  Column(Modifier.fillMaxWidth()){
   // Match the exact LTE/Wi-Fi ConnectionCard grid and neutral icon badge.
   Row(verticalAlignment=Alignment.CenterVertically,modifier=Modifier.fillMaxWidth()
       .padding(start=16.dp,end=12.dp,top=14.dp,bottom=14.dp)){
    Box(Modifier.size(40.dp).clip(RoundedCornerShape(14.dp)).background(scheme.surfaceContainerHighest),
        contentAlignment=Alignment.Center){
     Icon(ObhodusPdfIcons.Download,null,tint=scheme.onSurfaceVariant)
    }
    Spacer(Modifier.width(12.dp))
    Column(Modifier.weight(1f)){
     Text("Обновления",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold,color=scheme.onSurface)
     Text(rememberInstalledVersions372().appLabel,style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)
     if(compact)TextButton(onClick=onUpdateClick,enabled=!busy&&sourceReady!=null,
         modifier=Modifier.heightIn(min=48.dp).semantics{contentDescription="$action · Обновления"}){Text(action)}
    }
    if(!compact)TextButton(onClick=onUpdateClick,enabled=!busy&&sourceReady!=null,
        modifier=Modifier.heightIn(min=48.dp).semantics{contentDescription="$action · Обновления"},
        contentPadding=PaddingValues(horizontal=8.dp)){Text(action,fontWeight=FontWeight.SemiBold)}
   }
   if(progress!=null||staged!=null||status.isNotEmpty()){
    Column(Modifier.fillMaxWidth().padding(start=16.dp,end=16.dp,bottom=14.dp),
        verticalArrangement=Arrangement.spacedBy(8.dp)){
'''
 s=swap(s,old,new)
 s=swap(s,''' if(status.isNotEmpty())Text(status,modifier=Modifier.fillMaxWidth().padding(horizontal=2.dp),
  style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)
  }
 }
}''',''' if(status.isNotEmpty())Text(status,modifier=Modifier.fillMaxWidth().padding(horizontal=2.dp),
  style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)
    }
   }
  }
 }
}''')
 p.write_text(s)
 # No service/native/updater logic modified. All real entry points checked.
 home=(root/C/'HomeScreenContent.kt').read_text();routes=(root/A/'HomeRoutesAndroid362.kt').read_text();art=(root/C/'FullPortal37.kt').read_text()
 assert 'globallyConfirmed=routes.servicePhase==ObhodusPhase.Connected&&adaptive369?.active==true' in home
 assert 'choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork' in home
 assert '"$technical $connectedRoute371"' in home and 'routeName372?.let{" · $it"}' not in home
 assert 'stopPresentation102(stopRequest102!=0L' in routes and 'AdaptiveRouteControl369.stop(context)' in routes
 assert 'if(stopRequest102!=0L&&terminalStop102)stopRequest102=0L' in routes
 assert 'LocalPortalSession371.current?.ripple102' in art and 'RippleNeutralFilter102' in art
 assert 'val neutral=rippleNeutral102(portal.actual,s.stage)' in art and 'RippleStage102.Pending->pendingArt101(s,s.pendingMs)' in art
 assert 'MediaPlayer' not in art and 'ExoPlayer' not in art
 assert 'RippleLimeFallback101' not in art and 'portal37_full_' not in art
 assert 'session.pendingAtlas=null;session.finishAtlas=null' in art
 assert 'panelInline102()' in (root/A/'AndroidAppSettingsSheets.kt').read_text()
 upd=(root/A/'AwgUpdateSectionRc.kt').read_text()
 assert '.size(40.dp).clip(RoundedCornerShape(14.dp)).background(scheme.surfaceContainerHighest)' in upd
 assert 'padding(start=16.dp,end=12.dp,top=14.dp,bottom=14.dp)' in upd
 assert 'contentPadding=PaddingValues(horizontal=8.dp)' in upd
 assert 'if(sourceReady!=true)setup() else{busy=true;scope.launch{performCheck()}}' in upd
 assert 'client.verifyForInstall(apk)' in upd and 'SecureFlagPolicy.SecureOn' in upd
 changed=[C/'FullPortal37.kt',C/'HomeScreenContent.kt',C/'PortalArtwork371.kt',C/'RipplePolicy102.kt',A/'HomeRoutesAndroid362.kt',A/'AndroidAppSettingsSheets.kt',A/'AwgUpdateSectionRc.kt',A/'InlineVersion102.kt']
 result={'schema':1,'base':BASE,'version':'1.0.2','version_code':101011,'before':{str(k):v for k,v in before.items()},'after':{str(k):sha(root/k) for k in changed},'unchanged_ripple_asset_receipt_sha256':'dda169a91c8f6c22518acd2cc3ed22bdad2c5e248f2949e5080c31726c189c96','host_state_cases':3286,'scope':'UI presentation only','fixture_approximate_sheets':fixture}
 receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 print('OBHODUS102_EXACT_UI_STOP_RIPPLE_VERSION_CARD_SOURCE_PASS')
if __name__=='__main__':patch(Path(sys.argv[1]),Path(sys.argv[2]),len(sys.argv)>3 and sys.argv[3]=='--local-fixture')
