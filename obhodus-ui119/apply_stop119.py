from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2])
cc='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/'
ac='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/'
files={}
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def replace(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def cut(s,a,b):
 assert s.count(a)==1 and s.count(b)==1,(a,b);i=s.index(a);j=s.index(b,i);return s[:i]+s[j:]
def edit(path,before,fn):
 p=root/path;assert sha(p)==before,(path,sha(p),before);old=p.read_text();new=fn(old)
 assert old!=new,path;p.write_text(new);files[path]={'before':before,'after':sha(p)};return old,new
def index(s):
 s=cut(s,' fun returnOff(age:Long)', ' private fun local(id:Int)')
 s=replace(s,'internal fun returnAlpha117(progress:Float):Float{val t=progress.coerceIn(0f,1f);return 1f-t*t*(3f-2f*t)}\n','')
 s=s[:s.index('// CTA intent is one-shot. Its revision may restart an already-Off effect,')]+'''// The renderer must never retain a confirmed ring after proof loss, even
// in the frame before the state effect resets the session. A pending
// connection's existing cancel vignette remains its own neutral path.
internal fun proofLossStaticOff119(proof:Boolean,shownOn:Boolean,confirmedStage:Boolean)=
    !proof&&(shownOn||confirmedStage)
'''
 return s
oldIndex,newIndex=edit(cc+'RippleIndex111.kt','10712e3cf31bf906099d940900e32ad239fe2e0019e8fd556229315f62d1b8c0',index)
def full(s):
 s=replace(s,'var frostMix by mutableFloatStateOf(0f); var returnAlpha by mutableFloatStateOf(1f)','var frostMix by mutableFloatStateOf(0f)')
 s=cut(s,' var stopRevision118 by',' private val firstOriginal114=')
 s=replace(s,'fun requestCta113(a:OrbAction111){ctaIntent113=a;ctaAt113=TimeSource.Monotonic.markNow();if(a==OrbAction111.Stop)stopRevision118++}', '''fun requestCta113(a:OrbAction111){if(a!=OrbAction111.Start){clearCta113();return};ctaIntent113=a;ctaAt113=TimeSource.Monotonic.markNow()}''')
 s=cut(s,' fun returnCinematic113()', ' fun clearPages()')
 s=replace(s,' fun wantedClearForReturn111(){wanted=emptyList();pages.clear()}\n','')
 s=replace(s,'fun hideTransient(preserveIntent:Boolean=true){cinematic=false;stopOrbMode118=StopOrbMode118.None;finishKey118=0;if(!preserveIntent||!hasCta113(OrbAction111.Start))clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(RippleIndex111.OFF);stage=RippleStage102.Off;frostMix=0f;returnAlpha=1f;clearPages()}','fun hideTransient(preserveIntent:Boolean=true){cinematic=false;if(!preserveIntent||!hasCta113(OrbAction111.Start))clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(RippleIndex111.OFF);stage=RippleStage102.Off;frostMix=0f;clearPages()}')
 s=replace(s,''' fun static(on:Boolean,preserveIntent:Boolean=false,warmReverse118:Boolean=false){
  val warm=if(on&&warmReverse118)pages[firstStop118]else null
  cinematic=false;stopOrbMode118=StopOrbMode118.None;finishKey118=0;if(!preserveIntent)clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(if(on)RippleIndex111.ON else RippleIndex111.OFF);stage=if(on)RippleStage102.On else RippleStage102.Off;frostMix=if(on)1f else 0f;returnAlpha=1f;clearPages()
  if(on&&warmReverse118){if(warm!=null)pages[firstStop118]=warm;primeStop118()}
 }''',''' fun static(on:Boolean,preserveIntent:Boolean=false){
  cinematic=false;if(!preserveIntent)clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(if(on)RippleIndex111.ON else RippleIndex111.OFF);stage=if(on)RippleStage102.On else RippleStage102.Off;frostMix=if(on)1f else 0f;clearPages()
 }''')
 s=replace(s,'s.static(id==RippleIndex111.ON,warmReverse118=id==RippleIndex111.ON)','s.static(id==RippleIndex111.ON)')
 s=replace(s,'s.static(proof,warmReverse118=proof)','s.static(proof)')
 s=cut(s,'// Only accepted button stops own this clock.', '@Composable internal fun rememberFullPortal37(')
 s=replace(s,''' val stopKey118=stopEffectKey118(actual==RingMode37.Off,s.stopRevision118)
 LaunchedEffect(s,actual,visible,stopKey118){
  val duration=coroutineContext[MotionDurationScale]
  fun motionScale118():Float=duration?.scaleFactor ?: 1f
  fun reduced():Boolean=motionScale118()<=0f
  val proof=actual==RingMode37.On
  if(!visible||reduced()){
   if(s.hasCta113(OrbAction111.Stop))s.clearCta113()
   s.static(proof,preserveIntent=!visible);return@LaunchedEffect
  }
  val prior=s.stage
  if(stopMayRun118(actual==RingMode37.Off,visible,reduced(),s.hasCta113(OrbAction111.Stop))){
   s.takeCta113(OrbAction111.Stop)
   playStop118(s,RippleIndex111.stopFrames118(s.shown.id,s.finishKey118),::motionScale118)
   return@LaunchedEffect
  }''',''' LaunchedEffect(s,actual,visible){
  val duration=coroutineContext[MotionDurationScale]
  fun reduced():Boolean=(duration?.scaleFactor ?: 1f)<=0f
  val proof=actual==RingMode37.On
  if(!visible||reduced()){
   s.static(proof,preserveIntent=!visible);return@LaunchedEffect
  }
  val prior=s.stage''')
 # The accepted-start and waiting/finishing/cancel branches themselves are not rewritten.
 assert s.count('s.static(true,warmReverse118=true)')==2
 s=s.replace('s.static(true,warmReverse118=true)','s.static(true)')
 s=replace(s,';s.finishKey118=RippleIndex111.stopFinishKey118(b);s.stage=RippleStage102.Finishing',';s.stage=RippleStage102.Finishing')
 s=cut(s,'  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){','  }else {s.static(false,preserveIntent=phase==ObhodusPhase.Disconnected&&s.hasCta113(OrbAction111.Start))}')
 s=replace(s,''' LaunchedEffect(s,visible,phase,blocked,stage114,actual){
    val reduced=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
    if(cinematicMayRun114(visible,reduced)&&!blocked){
        if(stage114==RippleStage102.Off&&(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed))s.primeCta114()
        else if(stage114==RippleStage102.On&&actual==RingMode37.On)s.primeStop118()
    }
 }''',''' LaunchedEffect(s,visible,phase,blocked,stage114){
    val reduced=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
    if(cinematicMayRun114(visible,reduced)&&!blocked&&stage114==RippleStage102.Off&&
        (phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed))s.primeCta114()
 }''')
 s=replace(s,''' val shown=s.shown;val neutral=stopNeutral118(s.stopOrbMode118)||!proof&&(shown.id==RippleIndex111.ON||s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On||s.stage==RippleStage102.Returning)
 when(shown.id){RippleIndex111.OFF->Unit;RippleIndex111.ON->full111(s.on,s.returnAlpha,neutral);else->shown.image?.let{im->
 drawImage(im,srcOffset=IntOffset(RippleIndex111.left(shown.id),RippleIndex111.top(shown.id)),srcSize=IntSize(640,958),dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,alpha=s.returnAlpha,filterQuality=FilterQuality.Medium,colorFilter=if(neutral)RippleNeutralFilter102 else null)''',''' val shown=s.shown
 // Proof is authoritative even before LaunchedEffect resets the session:
 // display the static neutral OFF background immediately on connected loss.
 // Pending-cancel imagery remains neutral and unchanged.
 if(proofLossStaticOff119(proof,shown.id==RippleIndex111.ON,
     s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On))return@registeredFull37
 val neutral=!proof&&s.stage==RippleStage102.Returning
 when(shown.id){RippleIndex111.OFF->Unit;RippleIndex111.ON->full111(s.on,neutral=neutral);else->shown.image?.let{im->
 drawImage(im,srcOffset=IntOffset(RippleIndex111.left(shown.id),RippleIndex111.top(shown.id)),srcSize=IntSize(640,958),dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,filterQuality=FilterQuality.Medium,colorFilter=if(neutral)RippleNeutralFilter102 else null)''')
 return s
oldFull,newFull=edit(cc+'FullPortal37.kt','55e915e8cf6ece2a4ae020abe14837bfece4a536fa7f2d6204f1b9d35f05675b',full)
def home(s):
 s=replace(s,'''    val stopOrbMode118=session113?.stopOrbMode118?:StopOrbMode118.None
    val prepareHiddenOrb118=stopPrepareHiddenOrb118(stopOrbMode118,session113?.shown?.original==true,session113?.shown?.image!=null)
    val orb111=rememberInteractiveOrb111(orbVisible111,
        showIndependentOrb117(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed,originalOwnsOrb113,cinematicFallback113)||
            stopRestoreOrb118(stopOrbMode118,prepareHiddenOrb118),restForHandoff118=prepareHiddenOrb118)''','''    val orb111=rememberInteractiveOrb111(orbVisible111,showIndependentOrb117(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed,originalOwnsOrb113,cinematicFallback113))''')
 s=replace(s,'drawOrb=!originalOwnsOrb113,restForHandoff118=prepareHiddenOrb118)','drawOrb=!originalOwnsOrb113)')
 s=replace(s,',val onCinematicStop:(Boolean)->Unit=onStopOwned)',')')
 s=replace(s,'AdaptiveAction369.Stop->routes.onCinematicStop(choice.active)','AdaptiveAction369.Stop->routes.onStopOwned(choice.active)')
 return s
oldHome,newHome=edit(cc+'HomeScreenContent.kt','f379c851fef4b90d7b7feb173426a7f5a0ed0621fde13e98ce43762ce9e295d7',home)
def orb(s):
 s=replace(s,'    var stopSnapApplied118 by mutableStateOf(false)\n','')
 s=replace(s,'rememberInteractiveOrb111(visible:Boolean,showOrb:Boolean,restForHandoff118:Boolean=false)','rememberInteractiveOrb111(visible:Boolean,showOrb:Boolean)')
 s=replace(s,'LaunchedEffect(s,visible,showOrb,s.dragging,s.generation,restForHandoff118)','LaunchedEffect(s,visible,showOrb,s.dragging,s.generation)')
 s=cut(s,'        // The original frame owns the only visible sphere.','        if(s.dragging&&showOrb)return@LaunchedEffect')
 s=replace(s,'drawOrb:Boolean=true,restForHandoff118:Boolean=false)','drawOrb:Boolean=true)')
 s=replace(s,'val p=if(stopSnapRest118(restForHandoff118,session.stopSnapApplied118))OrbPoint111(OrbRestX111,OrbRestY111)else session.ball','val p=session.ball')
 return s
oldOrb,newOrb=edit(cc+'InteractiveOrb111.kt','2aedb813a98424f0aa1ff7aee895113920fdc75c6d33efca41e6407dd6bbb58b',orb)
# The resulting sprite renderer must be EXACTLY the pre-reverse .117 source,
# including its 220 ms existing sink/raise, drag/refraction and cache behavior.
assert files[cc+'InteractiveOrb111.kt']['after']=='ed94722ed8a9c0be703517fa12290b3c982ca865260e4a1d26428d009a0160bd'
def routes(s):
 s=replace(s,'fun stop114(wasActive:Boolean,cinematic:Boolean){','fun stop114(wasActive:Boolean){')
 s=replace(s,'onVisualAccepted(if(cinematic&&wasActive)OrbAction111.Stop else null);onHapticAccepted(null)','onVisualAccepted(null);onHapticAccepted(null)')
 s=replace(s,'profile,onConfigureWifi,{wasActive->stop114(wasActive,false)},presentationPhase102,','profile,onConfigureWifi,{wasActive->stop114(wasActive)},presentationPhase102,')
 s=replace(s,'OlcboxVpnState::elapsed37,stopOriginActive104,\n        onCinematicStop={wasActive->stop114(wasActive,true)}','OlcboxVpnState::elapsed37,stopOriginActive104')
 return s
oldRoutes,newRoutes=edit(ac+'HomeRoutesAndroid362.kt','abf61379993df6f433974694c956b98865125bc0a352a713799e5a1b2f98fd87',routes)

# Prove retained runtime branches and ownership contracts on effective source.
def between(s,a,b):
 i=s.index(a);j=s.index(b,i);return s[i:j]
oldConn=between(oldFull,'  if(actual==RingMode37.Pending){','  }else if(prior==RippleStage102.Pending&&s.attempt!=null){')
expected=oldConn.replace('s.static(true,warmReverse118=true)','s.static(true)').replace(';s.finishKey118=RippleIndex111.stopFinishKey118(b);s.stage=', ';s.stage=')
assert between(newFull,'  if(actual==RingMode37.Pending){','  }else if(prior==RippleStage102.Pending&&s.attempt!=null){')==expected
assert between(oldFull,'  }else if(prior==RippleStage102.Pending&&s.attempt!=null){','  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){')==between(newFull,'  }else if(prior==RippleStage102.Pending&&s.attempt!=null){','  }else {s.static(false,preserveIntent=phase==ObhodusPhase.Disconnected')
oldClock=between(oldFull,'private suspend fun playCinematic114(','// Only accepted button stops own this clock.')
assert oldClock.replace('s.static(id==RippleIndex111.ON,warmReverse118=id==RippleIndex111.ON)','s.static(id==RippleIndex111.ON)').replace('s.static(proof,warmReverse118=proof)','s.static(proof)')==between(newFull,'private suspend fun playCinematic114(','@Composable internal fun rememberFullPortal37(')
assert between(oldRoutes,'    fun start(wifi:Boolean,cinematic:Boolean){','    fun stop114(')==between(newRoutes,'    fun start(wifi:Boolean,cinematic:Boolean){','    fun stop114(')
assert between(oldIndex,' fun tick(ns:Long)',' fun returnOff(age:Long)')==between(newIndex,' fun tick(ns:Long)',' private fun local(id:Int)')
assert between(oldIndex,' private fun local(id:Int)','internal fun returnAlpha117')==between(newIndex,' private fun local(id:Int)','internal fun showIndependentOrb117')
# Same connecting gesture and visual clock/atlas decode; both button Stop and
# gesture Stop now share already-approved stop admission and status callbacks.
assert 'AdaptiveAction369.Start->{onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onCinematicAction()else routes.lte.onCinematicAction()}' in newHome
assert 'OrbAction111.Start->if(adaptive369.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()' in newHome
assert 'AdaptiveAction369.Stop->routes.onStopOwned(choice.active)' in newHome
assert 'OrbAction111.Stop,OrbAction111.Cancel->routes.onStopOwned(adaptive369.active)' in newHome
assert 'visualDispatch114({AdaptiveRouteControl369.stop(context)},{onVisualAccepted(null);onHapticAccepted(null)})' in newRoutes
assert 'if(a!=OrbAction111.Start){clearCta113();return}' in newFull
assert 'fun static(on:Boolean,preserveIntent:Boolean=false)' in newFull and 'frostMix=if(on)1f else 0f;clearPages()' in newFull
assert 'snapshotFlow{s.epoch to s.wanted}.collect' in newFull and 'check(pages.size<3)' in newFull
assert 'stage114==RippleStage102.Off&&' in newFull and 's.primeCta114()' in newFull
assert 'proofLossStaticOff119(proof,shown.id==RippleIndex111.ON,' in newFull
assert 'else {s.static(false,preserveIntent=phase==ObhodusPhase.Disconnected&&s.hasCta113(OrbAction111.Start))}' in newFull
for forbidden in ['stopRevision118','stopKey118','playStop118','primeStop118','warmReverse118','firstStop118','stopOrbMode118','stopFrames118','returnOff(','returnAlpha117','returnAlpha','returnCinematic113','wantedClearForReturn111','onCinematicStop','restForHandoff118','stopSnapApplied118','StopOrbMode118','OrbAction111.Stop)stopRevision118']:
 assert all(forbidden not in src for src in [newFull,newIndex,newHome,newOrb,newRoutes]),forbidden
out.write_text(json.dumps({'files':files,'connect_and_cancel_branches_exact_except_dead_reverse_warm_and_key':True,'connect_clock_exact_except_reverse_warm':True,'connect_index_paths_exact':True,'connect_admission_and_gestures_unchanged':True,'no_stop_atlas_preload_or_reverse_clock':True,'no_confirmed_stop_fade_or_replay':True,'proof_loss_static_off_first_frame':True,'stop_button_and_gesture_share_existing_dispatch':True,'sprite_renderer_exact_117':True},indent=2,sort_keys=True)+'\n')
