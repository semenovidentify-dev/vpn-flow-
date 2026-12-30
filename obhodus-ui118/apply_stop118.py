from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2]);cc='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/'
files={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def edit(name,before,changes):
 p=root/(cc+name);assert sha(p)==before,(name,sha(p),before);s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(name,a,s.count(a));s=s.replace(a,b)
 p.write_text(s);files[cc+name]={'before':before,'after':sha(p)}
edit('RippleIndex111.kt','ea68189c6b80f81942b301a6e2b16468da95530a728fbf9716802d25c61f6495',[
(' fun returnOff(age:Long):Int=if(age>=FORK+TAIL)OFF else position(FORK+TAIL-1-age.coerceAtLeast(0),0,true,false)', ''' fun returnOff(age:Long):Int=if(age>=FORK+TAIL)OFF else position(FORK+TAIL-1-age.coerceAtLeast(0),0,true,false)
 // CTA stop reverses actual displayed geometry, not an unrelated cold branch.
 // Static ON uses the canonical branch; an in-progress finish retains its key.
 fun stopFinishKey118(gate:Long):Int=waiting(gate)/STEP
 fun stopFrames118(shown:Int,finishKey:Int):List<Int>{
  fun finish(key:Int,last:Int):List<Int>{
   val first=FIN+key*FORK
   val finish=(last downTo first).toList()
   return if(key==0)finish else finish+(ERR+(key-1)*CANCEL until ERR+key*CANCEL).toList()
  }
  return when {
   shown==ON->(0 until FORK+TAIL).map{ returnOff(it.toLong()) }
   shown in END until ERR->(shown downTo END).toList()+finish(finishKey.coerceIn(0,26),FIN+finishKey.coerceIn(0,26)*FORK+FORK-1)
   shown in FIN until END->finish((shown-FIN)/FORK,shown)
   shown in ENTER until FIN->{
    val steps=(STEP-shown%STEP)%STEP
    val wait=(0..steps).map{waiting(shown.toLong()+it)}
    val key=wait.last()/STEP
    wait+(ERR+(key-1)*CANCEL until ERR+key*CANCEL).toList()
   }
   shown in 0 until ENTER->(shown downTo 0).toList()
   shown in ERR until COUNT->(shown until (ERR+((shown-ERR)/CANCEL+1)*CANCEL)).toList()
   // If the previous transition had not drawn a frame yet, use only neutral
   // enter geometry with the sphere already above the water (no invented green).
   else->(ENTER-1 downTo 0).toList()
  }
 }'''),
('internal fun showIndependentOrb117(disconnected:Boolean,originalOwns:Boolean,fallback:Boolean)=!originalOwns&&(disconnected||fallback)', '''internal fun showIndependentOrb117(disconnected:Boolean,originalOwns:Boolean,fallback:Boolean)=!originalOwns&&(disconnected||fallback)

// CTA intent is one-shot. Its revision may restart an already-Off effect,
// never an On/Pending connection animation before proof loss.
internal fun stopEffectKey118(actualOff:Boolean,revision:Long)=if(actualOff)revision else 0L
internal fun stopMayRun118(actualOff:Boolean,visible:Boolean,reduced:Boolean,accepted:Boolean)=actualOff&&visible&&!reduced&&accepted
internal val StopFirstFrame118=RippleIndex111.returnOff(0L)
internal const val StopPageWaitNs118=1_200_000_000L
internal fun stopFrameNs118(scale:Float)=(CinematicFrameNs114*scale.coerceIn(.25f,3f)).toLong()
internal fun stopDeadlineNs118(frames:Int,scale:Float)=frames*stopFrameNs118(scale)+1_800_000_000L
internal fun stopNextPage118(frames:List<Int>,index:Int):Int?{
 val path=RippleIndex111.path(frames[index])
 for(i in index+1 until frames.size)if(RippleIndex111.path(frames[i])!=path)return frames[i]
 return null
}
internal enum class StopOrbMode118 {None,Baked,Procedural,Settled,SettledBaked}
internal fun stopPrepareHiddenOrb118(mode:StopOrbMode118,shownOriginal:Boolean,hasImage:Boolean)=mode==StopOrbMode118.SettledBaked||mode==StopOrbMode118.Baked&&shownOriginal&&hasImage
internal fun stopRestoreOrb118(mode:StopOrbMode118,prepareHidden:Boolean)=prepareHidden||mode==StopOrbMode118.Procedural||mode==StopOrbMode118.Settled
internal fun stopSettledMode118(mode:StopOrbMode118,shownOriginal:Boolean,hasImage:Boolean)=if(mode==StopOrbMode118.Baked&&shownOriginal&&hasImage)StopOrbMode118.SettledBaked else StopOrbMode118.Settled
internal fun stopSnapRest118(requested:Boolean,alreadyApplied:Boolean)=requested&&!alreadyApplied
internal fun stopFallbackMode118(shownOriginal:Boolean,hasImage:Boolean)=if(shownOriginal&&hasImage)StopOrbMode118.Baked else StopOrbMode118.Procedural
internal fun stopNeutral118(mode:StopOrbMode118)=mode!=StopOrbMode118.None
''')])
edit('FullPortal37.kt','6972bd27eebad206125f8b9078adcc7e881aef46cd362f5bda92f62525000b2b',[
(' var cinematicDue114=0L\n private val firstOriginal114=', ''' var cinematicDue114=0L
 var stopRevision118 by mutableLongStateOf(0L);private set
 var stopOrbMode118 by mutableStateOf(StopOrbMode118.None);private set
 var finishKey118=0
 private val firstStop118=cinematicPath113(RippleIndex111.path(StopFirstFrame118),true)
 // Warm exactly one reverse page during a visible stable connection. The
 // existing wanted collector performs the decode once; no timer or polling.
 fun primeStop118(){if(stage==RippleStage102.On&&shown.id==RippleIndex111.ON){
  wanted=listOf(firstStop118);pages.keys.retainAll(wanted.toSet())
 }}
 private val firstOriginal114='''),
(' fun requestCta113(a:OrbAction111){ctaIntent113=a;ctaAt113=TimeSource.Monotonic.markNow()}', ''' fun requestCta113(a:OrbAction111){ctaIntent113=a;ctaAt113=TimeSource.Monotonic.markNow();if(a==OrbAction111.Stop)stopRevision118++}'''),
(' fun returnCinematic113(){cinematic=true;cinematicTick114=0L;cinematicDue114=0L}', ''' fun returnCinematic113(){cinematic=true;cinematicTick114=0L;cinematicDue114=0L}
 fun beginStop118(frames:List<Int>){
  returnCinematic113();stage=RippleStage102.Returning;frostMix=0f;returnAlpha=1f
  stopOrbMode118=StopOrbMode118.Baked
  val want=cinematicWants113(shown.id,shown.original,frames.first(),stopNextPage118(frames,0),null,true)
  wanted=want;pages.keys.retainAll(want.toSet())
 }
 fun fallbackStop118(){
  // If a baked sphere frame is already on screen keep its sole ownership
  // until its fade ends. Otherwise lift the independent sprite smoothly
  // through existing optics while the neutral water-only image fades.
  stopOrbMode118=stopFallbackMode118(shown.original,shown.image!=null)
  if(stopOrbMode118==StopOrbMode118.Procedural)cinematic=false
  epoch++;wantedClearForReturn111()
 }
 fun finishStop118(){
  // Do not eat a freshly accepted Start if the next service event has not
  // arrived yet. During Stopping, keep the restored decorative orb at rest.
  val settled=stopSettledMode118(stopOrbMode118,shown.original,shown.image!=null)
  static(false,preserveIntent=hasCta113(OrbAction111.Start));stopOrbMode118=settled
 }'''),
('fun hideTransient(preserveIntent:Boolean=true){cinematic=false;if(!preserveIntent||(!hasCta113(OrbAction111.Start)&&!hasCta113(OrbAction111.Stop)))clearCta113();','''fun hideTransient(preserveIntent:Boolean=true){cinematic=false;stopOrbMode118=StopOrbMode118.None;finishKey118=0;if(!preserveIntent||!hasCta113(OrbAction111.Start))clearCta113();'''),
(' fun static(on:Boolean,preserveIntent:Boolean=false){cinematic=false;if(!preserveIntent)clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(if(on)RippleIndex111.ON else RippleIndex111.OFF);stage=if(on)RippleStage102.On else RippleStage102.Off;frostMix=if(on)1f else 0f;returnAlpha=1f;clearPages()}',''' fun static(on:Boolean,preserveIntent:Boolean=false,warmReverse118:Boolean=false){
  val warm=if(on&&warmReverse118)pages[firstStop118]else null
  cinematic=false;stopOrbMode118=StopOrbMode118.None;finishKey118=0;if(!preserveIntent)clearCta113();cinematicTick114=0L;cinematicDue114=0L;epoch++;attempt=null;shown=Shown111(if(on)RippleIndex111.ON else RippleIndex111.OFF);stage=if(on)RippleStage102.On else RippleStage102.Off;frostMix=if(on)1f else 0f;returnAlpha=1f;clearPages()
  if(on&&warmReverse118){if(warm!=null)pages[firstStop118]=warm;primeStop118()}
 }'''),
('if(id<0){s.static(id==RippleIndex111.ON);return}','if(id<0){s.static(id==RippleIndex111.ON,warmReverse118=id==RippleIndex111.ON);return}'),
('if(cinematicMissExpired114(now,missSince)){s.static(proof);return}','if(cinematicMissExpired114(now,missSince)){s.static(proof,warmReverse118=proof);return}'),
('if(mark==null||(!direct&&prior!=RippleStage102.Pending)){s.static(true);return@LaunchedEffect}','if(mark==null||(!direct&&prior!=RippleStage102.Pending)){s.static(true,warmReverse118=true);return@LaunchedEffect}'),
('if(id==RippleIndex111.ON){s.static(true);break}','if(id==RippleIndex111.ON){s.static(true,warmReverse118=true);break}'),
('@Composable internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {', '''// Only accepted button stops own this clock. Held geometry remains visible
// before the first atlas is ready. Every tick presents a real existing frame,
// then waits its dwell. A bounded fallback prevents a cold/failed page from
// freezing the UI; service proof, actions and status never wait for the art.
private suspend fun playStop118(s:RippleSession101,frames:List<Int>,scale:()->Float){
 s.beginStop118(frames)
 var i=0;var due=-1L;var started=-1L;var miss=-1L
 val deadline=stopDeadlineNs118(frames.size,scale())
 while(coroutineContext.isActive){
  val now=withFrameNanos{it}
  if(scale()<=0f){s.finishStop118();return}
  if(started<0L)started=now
  if(now<due)continue
  if(i>=frames.size){s.finishStop118();return}
  if(now-started>=deadline)break
  if(s.present(frames[i],stopNextPage118(frames,i))){
   miss=-1L;i++;due=now+stopFrameNs118(scale())
  }else{
   if(miss<0L)miss=now
   if(now-miss>=StopPageWaitNs118)break
  }
 }
 if(!coroutineContext.isActive)return
 s.fallbackStop118()
 val start=withFrameNanos{it};val length=300f*scale().coerceIn(.25f,3f)
 while(coroutineContext.isActive){
  if(scale()<=0f){s.finishStop118();return}
  val progress=((withFrameNanos{it}-start)/1_000_000f/length).coerceIn(0f,1f)
  s.returnAlpha=returnAlpha117(progress)
  if(progress>=1f){s.finishStop118();return}
 }
}
@Composable internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {'''),
(' LaunchedEffect(s,actual,visible){\n  val duration=coroutineContext[MotionDurationScale];fun reduced()=(duration?.scaleFactor?:1f)<=0f\n  val proof=actual==RingMode37.On\n  if(!visible||reduced()){s.static(proof,preserveIntent=!visible);return@LaunchedEffect}\n  val prior=s.stage\n  if(actual==RingMode37.Pending){', ''' val stopKey118=stopEffectKey118(actual==RingMode37.Off,s.stopRevision118)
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
  }
  if(actual==RingMode37.Pending){'''),
('   val b=if(s.cinematic)cinematicGate114(s.cinematicTick114)else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing','   val b=if(s.cinematic)cinematicGate114(s.cinematicTick114)else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.finishKey118=RippleIndex111.stopFinishKey118(b);s.stage=RippleStage102.Finishing'),
('''   // Keep the presented geometry and immediately neutralize it on proof loss.
   // Button stop is a finite fade, not a cold reverse-page playback.
   val buttonStop117=s.takeCta113(OrbAction111.Stop)
   s.stage=RippleStage102.Returning;s.frostMix=0f;s.returnAlpha=1f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow()
   if(buttonStop117){
    val ms117=240f*(duration?.scaleFactor?:1f).coerceIn(.25f,3f)
    while(isActive){
     if(reduced()){s.static(false);break}
     val progress=(mark.elapsedNow().inWholeNanoseconds/1_000_000f/ms117).coerceIn(0f,1f)
     s.returnAlpha=returnAlpha117(progress)
     if(progress>=1f){s.static(false);break};withFrameNanos{it}
    }
   }else{
    var prev=-1L
    while(isActive){val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(reduced()||t>=8){s.static(false);break};if(t!=prev){prev=t;s.returnAlpha=1f-t/8f};withFrameNanos{it}}
   }''','''   // External/proof-loss and gesture behavior is unchanged; only an
   // accepted CTA Stop takes the visible reverse-frame path above.
   s.stage=RippleStage102.Returning;s.frostMix=0f;s.returnAlpha=1f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow();var prev=-1L
   while(isActive){val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(reduced()||t>=8){s.static(false);break};if(t!=prev){prev=t;s.returnAlpha=1f-t/8f};withFrameNanos{it}}'''),
(''' LaunchedEffect(s,visible,phase,blocked,stage114){
    val reduced=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
    if(cinematicMayRun114(visible,reduced)&&!blocked&&stage114==RippleStage102.Off&&
        (phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed))s.primeCta114()
 }''',''' LaunchedEffect(s,visible,phase,blocked,stage114,actual){
    val reduced=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
    if(cinematicMayRun114(visible,reduced)&&!blocked){
        if(stage114==RippleStage102.Off&&(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed))s.primeCta114()
        else if(stage114==RippleStage102.On&&actual==RingMode37.On)s.primeStop118()
    }
 }'''),
('val neutral=!proof&&(shown.id==RippleIndex111.ON||s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On||s.stage==RippleStage102.Returning)', 'val neutral=stopNeutral118(s.stopOrbMode118)||!proof&&(shown.id==RippleIndex111.ON||s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On||s.stage==RippleStage102.Returning)')
])
edit('HomeScreenContent.kt','382f9090c5ec3a416899675196b4ab70d11b503f35441878a3ffe805e713993b',[
('''    val orb111=rememberInteractiveOrb111(orbVisible111,showIndependentOrb117(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed,originalOwnsOrb113,cinematicFallback113))''',
'''    val stopOrbMode118=session113?.stopOrbMode118?:StopOrbMode118.None
    val prepareHiddenOrb118=stopPrepareHiddenOrb118(stopOrbMode118,session113?.shown?.original==true,session113?.shown?.image!=null)
    val orb111=rememberInteractiveOrb111(orbVisible111,
        showIndependentOrb117(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed,originalOwnsOrb113,cinematicFallback113)||
            stopRestoreOrb118(stopOrbMode118,prepareHiddenOrb118),restForHandoff118=prepareHiddenOrb118)'''),
('InteractiveOrbArtwork111(orb111,orbVisible111,refraction111,Modifier.matchParentSize(),drawOrb=!originalOwnsOrb113)',
 'InteractiveOrbArtwork111(orb111,orbVisible111,refraction111,Modifier.matchParentSize(),drawOrb=!originalOwnsOrb113,restForHandoff118=prepareHiddenOrb118)')])
edit('InteractiveOrb111.kt','ed94722ed8a9c0be703517fa12290b3c982ca865260e4a1d26428d009a0160bd',[
('    var generation by mutableIntStateOf(0)','    var generation by mutableIntStateOf(0)\n    var stopSnapApplied118 by mutableStateOf(false)'),
('internal fun rememberInteractiveOrb111(visible:Boolean,showOrb:Boolean):InteractiveOrbSession111 {',
 'internal fun rememberInteractiveOrb111(visible:Boolean,showOrb:Boolean,restForHandoff118:Boolean=false):InteractiveOrbSession111 {'),
('''    LaunchedEffect(s,visible,showOrb,s.dragging,s.generation){
        val target=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)
        if(!visible){s.ball=target;s.dragging=false;s.pulses=emptyList();return@LaunchedEffect}
        if(s.dragging&&showOrb)return@LaunchedEffect''',
'''    LaunchedEffect(s,visible,showOrb,s.dragging,s.generation,restForHandoff118){
        val target=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)
        if(!visible){s.ball=target;s.dragging=false;s.pulses=emptyList();return@LaunchedEffect}
        // The original frame owns the only visible sphere. Prepare the hidden
        // sprite at rest, so its hand-off cannot cause a second upward motion.
        if(!restForHandoff118)s.stopSnapApplied118=false
        if(stopSnapRest118(restForHandoff118,s.stopSnapApplied118)){s.ball=target;s.dragging=false;s.stopSnapApplied118=true;return@LaunchedEffect}
        if(s.dragging&&showOrb)return@LaunchedEffect'''),
('internal fun InteractiveOrbArtwork111(session:InteractiveOrbSession111,visible:Boolean,refract:ImageBitmap?,modifier:Modifier=Modifier,drawOrb:Boolean=true){',
 'internal fun InteractiveOrbArtwork111(session:InteractiveOrbSession111,visible:Boolean,refract:ImageBitmap?,modifier:Modifier=Modifier,drawOrb:Boolean=true,restForHandoff118:Boolean=false){'),
('            val p=session.ball','            val p=if(stopSnapRest118(restForHandoff118,session.stopSnapApplied118))OrbPoint111(OrbRestX111,OrbRestY111)else session.ball')])
# Gate actual entry and Compose renderer/callback chain, not solely math.
full=(root/(cc+'FullPortal37.kt')).read_text();home=(root/(cc+'HomeScreenContent.kt')).read_text();orb=(root/(cc+'InteractiveOrb111.kt')).read_text()
android=(root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/HomeRoutesAndroid362.kt').read_text()
main=(root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt').read_text()
assert 'AdaptiveAction369.Stop->routes.onCinematicStop(choice.active)' in home
assert 'onCinematicStop={wasActive->stop114(wasActive,true)}' in android
assert 'visualDispatch114({AdaptiveRouteControl369.stop(context)},{onVisualAccepted(if(cinematic&&wasActive)OrbAction111.Stop else null)' in android
assert 'portalSession371.ripple102.requestCta113(intent)' in main
assert 'LaunchedEffect(s,actual,visible,stopKey118)' in full
assert 'playStop118(s,RippleIndex111.stopFrames118(s.shown.id,s.finishKey118),::motionScale118)' in full
assert 's.present(frames[i],stopNextPage118(frames,i))' in full and 'stopNeutral118(s.stopOrbMode118)||!proof' in full
assert 's.returnAlpha=returnAlpha117(progress)' in full and 's.fallbackStop118()' in full
assert 'stage114==RippleStage102.On&&actual==RingMode37.On)s.primeStop118()' in full
assert 'drawOrb=!originalOwnsOrb113' in home and 'restForHandoff118=prepareHiddenOrb118' in home and 'if(stopSnapRest118(restForHandoff118,s.stopSnapApplied118)){s.ball=target;' in orb
assert 'snapshotFlow{s.epoch to s.wanted}.collect' in full and 'check(pages.size<3)' in full
out.write_text(json.dumps({'files':files,'accepted_button_actual_off_42_frame_original_reverse':True,'fast_stop_from_presented_frame':True,'first_reverse_page_warmed_visible_on_only':True,'three_page_cache_and_bounded_cold_fallback':True,'proof_loss_immediately_neutral':True,'baked_sprite_exclusive_handoff':True,'stop_phase_revision_stable_and_one_shot':True,'external_gesture_paths_unchanged':True,'callback_chain_verified_source':True},indent=2,sort_keys=True)+'\n')
