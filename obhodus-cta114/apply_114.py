from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def r(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
files={}
def edit(name,fn):
 p=next(root.rglob(name));before=sha(p);p.write_text(fn(p.read_text()));files[str(p.relative_to(root))]={'before':before,'after':sha(p)}
def home(s):
 s=r(s,'internal data class HomeRoute362(val phase:ObhodusPhase,val available:Boolean,val onAction:()->Unit)','internal data class HomeRoute362(val phase:ObhodusPhase,val available:Boolean,val onAction:()->Unit,val onCinematicAction:()->Unit=onAction)')
 s=r(s,'val stopOriginActive104:Boolean?=null)','val stopOriginActive104:Boolean?=null,val onCinematicStop:(Boolean)->Unit=onStopOwned)')
 s=r(s,'    val cinematicSession113=LocalPortalSession371.current?.ripple102\n','')
 s=r(s,'AdaptiveAction369.Stop->{cinematicSession113?.requestCta113(OrbAction111.Stop);routes.onStopOwned(choice.active)}','AdaptiveAction369.Stop->routes.onCinematicStop(choice.active)')
 s=r(s,'AdaptiveAction369.Cancel->{cinematicSession113?.clearCta113();routes.onStopOwned(choice.active)}','AdaptiveAction369.Cancel->routes.onStopOwned(choice.active)')
 s=r(s,'AdaptiveAction369.Start->{cinematicSession113?.requestCta113(OrbAction111.Start);onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()}','AdaptiveAction369.Start->{onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onCinematicAction()else routes.lte.onCinematicAction()}')
 s=r(s,'''val cinematicFallback113 by remember(session113) { androidx.compose.runtime.derivedStateOf {
        session113?.cinematic==true && session113.shown.id==RippleIndex111.OFF &&
            (session113.stage==RippleStage102.Pending||session113.stage==RippleStage102.Finishing)
    } }''','''val cinematicFallback113 by remember(session113,phase) { androidx.compose.runtime.derivedStateOf {
        session113!=null && session113.shown.id==RippleIndex111.OFF &&
            ((session113.cinematic && (session113.stage==RippleStage102.Pending||session113.stage==RippleStage102.Finishing)) ||
             ((phase==ObhodusPhase.Connecting||phase==ObhodusPhase.Connected)&&session113.hasCta113(OrbAction111.Start)))
    } }''')
 s=r(s,'orbOwner111?.orbClaim111={x,y,w,h->','orbOwner111?.orbClaim111=if(orbVisible111) {x,y,w,h->')
 s=r(s,'t==OrbTouch111.VisibleOrb||t==OrbTouch111.HiddenZone\n        }','t==OrbTouch111.VisibleOrb||t==OrbTouch111.HiddenZone\n        } else null')
 return s
edit('HomeScreenContent.kt',home)
edit('InteractiveOrb111.kt',lambda s:r(s,'LaunchedEffect(s){\n        s.image=withContext(Dispatchers.Default)','LaunchedEffect(s,visible){\n        if(!visible||s.image!=null)return@LaunchedEffect\n        s.image=withContext(Dispatchers.Default)'))
def routes(s):
 s=r(s,'import org.olcbox.app.ui.features.home.HomeRoute362','import org.olcbox.app.ui.features.home.OrbAction111\nimport org.olcbox.app.ui.features.home.visualDispatch114\nimport org.olcbox.app.ui.features.home.HomeRoute362')
 s=r(s,'fun rememberHomeRoutes362(onConfigureWifi:()->Unit)','fun rememberHomeRoutes362(onVisualAccepted:(OrbAction111?)->Unit={},onConfigureWifi:()->Unit)')
 s=r(s,'    var pending by rememberSaveable { mutableStateOf<Boolean?>(null) }','    var pending by rememberSaveable { mutableStateOf<Boolean?>(null) }\n    var pendingCinematic114 by rememberSaveable { mutableStateOf(false) }')
 s=r(s,'''    fun start(wifi:Boolean){
        if(!AdaptiveRouteControl369.start(context,wifi))
            message("Не удалось начать подключение")
    }''','''    fun start(wifi:Boolean,cinematic:Boolean){
        if(!visualDispatch114({AdaptiveRouteControl369.start(context,wifi)},{onVisualAccepted(if(cinematic)OrbAction111.Start else null)}))
            message("Не удалось начать подключение")
    }''')
 s=r(s,'''        val wifi=pending;pending=null
        if(wifi!=null&&result.resultCode==Activity.RESULT_OK)start(wifi)''','''        val wifi=pending;pending=null
        val cinematic=pendingCinematic114;pendingCinematic114=false
        if(wifi!=null&&result.resultCode==Activity.RESULT_OK)start(wifi,cinematic)''')
 s=r(s,'fun action(wifi:Boolean){','fun action(wifi:Boolean,cinematic:Boolean=false){')
 s=r(s,'if(ask!=null){pending=wifi;consent.launch(ask)}else start(wifi)','if(ask!=null){pending=wifi;pendingCinematic114=cinematic;consent.launch(ask)}else start(wifi,cinematic)')
 s=s.replace('            pending=null\n            message(', '            pending=null;pendingCinematic114=false\n            message(')
 s=r(s,'''    return HomeRoutesState362(
        HomeRoute362(ltePhase102,networks.first,{action(false)}),
        HomeRoute362(wifiPhase102,networks.second,{action(true)}),
        profile,onConfigureWifi,{wasActive->
            if(stopRequest102==0L&&AdaptiveRouteControl369.stop(context)){''','''    fun stop114(wasActive:Boolean,cinematic:Boolean){
            if(stopRequest102==0L&&visualDispatch114({AdaptiveRouteControl369.stop(context)},{onVisualAccepted(if(cinematic&&wasActive)OrbAction111.Stop else null)})){''')
 s=r(s,'''        },presentationPhase102,systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37,stopOriginActive104
    )''','''    }
    return HomeRoutesState362(
        HomeRoute362(ltePhase102,networks.first,{action(false)},{action(false,true)}),
        HomeRoute362(wifiPhase102,networks.second,{action(true)},{action(true,true)}),
        profile,onConfigureWifi,{wasActive->stop114(wasActive,false)},presentationPhase102,
        systemMode?.let{it.alwaysOn||it.lockdown}==true,OlcboxVpnState::elapsed37,stopOriginActive104,
        onCinematicStop={wasActive->stop114(wasActive,true)}
    )''')
 return s
edit('HomeRoutesAndroid362.kt',routes)
edit('AndroidMainScreen.kt',lambda s:r(s,'val routes362=rememberHomeRoutes362 {','''val routes362=rememberHomeRoutes362(onVisualAccepted={intent->
        if(intent==null)portalSession371.ripple102.clearCta113() else portalSession371.ripple102.requestCta113(intent)
    }) {'''))
def index(s):
 s=r(s,'elapsedMs in 0L..2000L','elapsedMs in 0L..8000L')
 return s+'''
// The clock is decorative: only presented original frames advance its index.
// Transport proof is independent and still gates every finish and green draw.
internal const val CinematicFrameNs114=33_000_000L
internal const val CinematicMissNs114=4_000_000_000L
internal fun cinematicGate114(nextTick:Long):Long = maxOf(RippleIndex111.STEP.toLong(),((nextTick.coerceAtLeast(0)+RippleIndex111.STEP-1)/RippleIndex111.STEP)*RippleIndex111.STEP)
internal fun cinematicCanAdvance114(ready:Boolean,now:Long,due:Long)=ready&&now>=due
internal fun cinematicMissExpired114(now:Long,since:Long)=since>=0L&&now-since>=CinematicMissNs114
internal fun visualDispatch114(dispatch:()->Boolean,onAccepted:()->Unit):Boolean{val ok=dispatch();if(ok)onAccepted();return ok}
internal fun cinematicMayRun114(visible:Boolean,reduced:Boolean)=visible&&!reduced
internal fun cinematicCanPublish114(owner:Long,current:Long,desired:Boolean)=owner==current&&desired
'''
edit('RippleIndex111.kt',index)
def renderer(s):
 s=r(s,'import kotlinx.coroutines.flow.collectLatest','import kotlinx.coroutines.flow.collect')
 s=r(s,'var epoch=0L;private set','var epoch by mutableLongStateOf(0L);private set')
 s=r(s,' var cinematic by mutableStateOf(false);private set',''' var cinematic by mutableStateOf(false);private set
 var cinematicTick114=0L
 var cinematicDue114=0L
 private val firstOriginal114=cinematicPath113(RippleIndex111.path(0),true)
 fun primeCta114(){if(stage==RippleStage102.Off){wanted=listOf(firstOriginal114);pages.keys.retainAll(wanted.toSet())}}
''')
 s=r(s,'fun returnCinematic113(){cinematic=true}','fun returnCinematic113(){cinematic=true;cinematicTick114=0L;cinematicDue114=0L}')
 s=r(s,'fun hideTransient(){cinematic=false;clearCta113();epoch++;','fun hideTransient(preserveIntent:Boolean=true){cinematic=false;if(!preserveIntent||(!hasCta113(OrbAction111.Start)&&!hasCta113(OrbAction111.Stop)))clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;')
 s=r(s,'fun begin(original:Boolean=false){hideTransient();cinematic=original;attempt=TimeSource.Monotonic.markNow();stage=RippleStage102.Pending}','''fun begin(original:Boolean=false){
   val warm=if(original)pages[firstOriginal114]else null
   hideTransient(false);cinematic=original;attempt=TimeSource.Monotonic.markNow();stage=RippleStage102.Pending
   if(warm!=null)pages[firstOriginal114]=warm
 }''')
 s=r(s,'fun static(on:Boolean){cinematic=false;clearCta113();epoch++;','fun static(on:Boolean,preserveIntent:Boolean=false){cinematic=false;if(!preserveIntent)clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;')
 s=r(s,'if(epoch==owner&&path in wanted){pages.keys.retainAll(wanted.toSet());check(pages.size<3);pages[path]=image}','if(cinematicCanPublish114(owner,epoch,path in wanted)){pages.keys.retainAll(wanted.toSet());check(pages.size<3);pages[path]=image}')
 s=r(s,'fun present(id:Int,next:Int?,branch:Int?=null){','fun present(id:Int,next:Int?,branch:Int?=null):Boolean{')
 s=r(s,'if(id<0){if(shown.id!=id)shown=Shown111(id);clearPages();return}','if(id<0){if(shown.id!=id)shown=Shown111(id);clearPages();return true}')
 s=r(s,'pages.keys.retainAll(want.toSet());if(wanted!=want)wanted=want\n }','pages.keys.retainAll(want.toSet());if(wanted!=want)wanted=want\n  return shown.id==id&&shown.original==cinematic&&shown.image!=null\n }')
 s=r(s,'suspend fun loadWanted(paths:List<String>){val owner=epoch','suspend fun loadWanted(owner:Long,paths:List<String>){')
 s=r(s,'LaunchedEffect(s,visible){if(visible)snapshotFlow{s.wanted}.collectLatest{s.loadWanted(it)}}','LaunchedEffect(s,visible){if(visible)snapshotFlow{s.epoch to s.wanted}.collect{(owner,paths)->s.loadWanted(owner,paths)}}')
 s=r(s,'if(!visible||reduced()){s.static(proof);return@LaunchedEffect}','if(!visible||reduced()){s.static(proof,preserveIntent=!visible);return@LaunchedEffect}')
 s=r(s,'s.begin(s.takeCta113(OrbAction111.Start));val mark=checkNotNull(s.attempt);var prev=-1L','''s.begin(s.takeCta113(OrbAction111.Start))
   if(s.cinematic){playCinematic114(s,false,::reduced,RippleIndex111::waiting);return@LaunchedEffect}
   val mark=checkNotNull(s.attempt);var prev=-1L''')
 s=r(s,'val b=if(direct)RippleIndex111.STEP.toLong()else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing','''val b=if(s.cinematic)cinematicGate114(s.cinematicTick114)else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing
   if(s.cinematic){
    val pick:(Long)->Int={RippleIndex111.position(it,b,true,false)}
    playCinematic114(s,true,::reduced,pick,{t->if(t<b)pick(b)else null},{t->s.frostMix=((t-b).toFloat()/(RippleIndex111.FORK+RippleIndex111.TAIL)).coerceIn(0f,1f)})
    return@LaunchedEffect
   }''')
 s=r(s,'val mark=checkNotNull(s.attempt);val b=RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Returning','''val mark=checkNotNull(s.attempt);val b=if(s.cinematic)cinematicGate114(s.cinematicTick114)else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Returning
   if(s.cinematic){
    if(s.cinematicTick114==0L){s.static(false);return@LaunchedEffect}
    val pick:(Long)->Int={RippleIndex111.position(it,b,false,true)}
    playCinematic114(s,false,::reduced,pick,{t->if(t<b)pick(b)else null});return@LaunchedEffect
   }''')
 a='''   val mark=TimeSource.Monotonic.markNow();val pick:(Long)->Int={RippleIndex111.returnOff(it)}
   var prev=-1L
   while(isActive){if(reduced()){s.static(false);break};val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds)
    if(t!=prev){prev=t;val id=pick(t);if(id==RippleIndex111.OFF){s.static(false);break};s.present(id,next111(t,id,pick))};withFrameNanos{it}}'''
 s=r(s,a,'''   playCinematic114(s,false,::reduced,RippleIndex111::returnOff)''')
 s=r(s,'  }else s.static(false)\n }','''  }else {s.static(false,preserveIntent=phase==ObhodusPhase.Disconnected&&s.hasCta113(OrbAction111.Start))}
 }''')
 # Prime after the old terminal paths only when still visible, not reduced.
 
 
 anchor='@Composable internal fun rememberFullPortal37('
 helper='''/** One bounded page cache. Wait for a presentable frame before moving the
 * original clock. This only changes decorative pacing; proof/status never waits. */
private suspend fun playCinematic114(s:RippleSession101,proof:Boolean,reduced:()->Boolean,
    pick:(Long)->Int,branch:(Long)->Int?={null},onFrame:(Long)->Unit={}){
 var missSince=-1L
 while(coroutineContext.isActive){
  val now=withFrameNanos{it}
  if(reduced()){s.static(proof);return}
  if(now<s.cinematicDue114)continue
  val tick=s.cinematicTick114;val id=pick(tick)
  if(id<0){s.static(id==RippleIndex111.ON);return}
  val ready=s.present(id,next111(tick,id,pick),branch(tick))
  if(cinematicCanAdvance114(ready,now,s.cinematicDue114)){
   missSince=-1L;onFrame(tick);s.cinematicTick114=tick+1;s.cinematicDue114=now+CinematicFrameNs114
  }else{
   if(missSince<0L)missSince=now
   if(cinematicMissExpired114(now,missSince)){s.static(proof);return}
  }
 }
}
'''
 s=r(s,anchor,helper+anchor)
 s=r(s,' return FullPortal37(actual,s,visible)', ''' val stage114=s.stage
 LaunchedEffect(s,visible,phase,blocked,stage114){
    val reduced=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
    if(cinematicMayRun114(visible,reduced)&&!blocked&&stage114==RippleStage102.Off&&
        (phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed))s.primeCta114()
 }
 return FullPortal37(actual,s,visible)''')
 return s
edit('FullPortal37.kt',renderer)
assert files=={'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt': {'after': 'a73c63f51906fa41926b8d7d5dca45047692a3b2a0d7abf2d043eb4cc0e1bd72', 'before': 'b096a701698267916eee7987c3a571699191a8dadd3d65558a69188f703764e0'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/HomeRoutesAndroid362.kt': {'after': 'b519f94f8c73c09676031ccadcf8deaab59732b94529531f503f198bc724b5c9', 'before': '55c2b83eae20546cff4f1d843836c0445d3873fae97319707ea836bee6aebbdf'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt': {'after': '873c48fdd090d501d4a92a09ea78abc84d95b9a35c422f1e9834338fda4abebe', 'before': 'f52e40361a54a634b15c60cca9b988229f7438d356a8417215fee8c1d195c764'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt': {'after': '8cfe2a10366529fbbf2b32134a7a1d3c14aa6b60de0c1328678bed9a8448310e', 'before': '3f4b6befb56c8f2a7e6746d086b5bae899e31db06c3a676136b94b9eb1880504'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/InteractiveOrb111.kt': {'after': 'b5682af1779015ac5a8b7bfe42c674ca3ef532b5aa741bffb3550f326567111d', 'before': '96f1a0fa34be84c75acd5ce27d5cf549837e1049e5597bff297457e72f3780b1'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/RippleIndex111.kt': {'after': 'bdf6faa2d3f5a167be99f9420736a07a9f66d88f3a4533d09e119f29802b05cd', 'before': 'eec446ae3fe12d3f72c256f2eabf893ada457f0bb92444f4f98761a10c2d33ca'}}
out.write_text(json.dumps({'files':files,'accepted_cta_only':True,'permission_modality_preserved':True,'visible_frame_clock':True,'single_cache_sequential_loader':True,'foreground_idle_first_page_only':True,'truth_gate_unchanged':True,'hidden_sprite_decode_gated':True,'hidden_gesture_claim_released':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS114_ACCEPTED_CTA_VISIBLE_CLOCK_SOURCE_PASS')
