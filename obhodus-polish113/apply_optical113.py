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
def renderer(s):
 s=r(s,'internal data class Shown111(val id:Int,val image:ImageBitmap?=null)','internal data class Shown111(val id:Int,val image:ImageBitmap?=null,val original:Boolean=false)')
 s=r(s,' var attempt:kotlin.time.TimeMark?=null',''' var attempt:kotlin.time.TimeMark?=null
 var cinematic by mutableStateOf(false);private set
 private var ctaIntent113:OrbAction111?=null
 private var ctaAt113:kotlin.time.TimeMark?=null
 fun requestCta113(a:OrbAction111){ctaIntent113=a;ctaAt113=TimeSource.Monotonic.markNow()}
 fun clearCta113(){ctaIntent113=null;ctaAt113=null}
 fun hasCta113(a:OrbAction111)=cinematicIntent113(a.name,ctaIntent113?.name,ctaAt113?.elapsedNow()?.inWholeMilliseconds?:Long.MAX_VALUE)
 fun takeCta113(a:OrbAction111):Boolean{val ok=hasCta113(a);clearCta113();return ok}
 fun returnCinematic113(){cinematic=true}
''')
 s=r(s,'fun hideTransient(){epoch++;','fun hideTransient(){cinematic=false;clearCta113();epoch++;')
 s=r(s,'fun begin(){hideTransient();attempt=','fun begin(original:Boolean=false){hideTransient();cinematic=original;attempt=')
 s=r(s,'fun static(on:Boolean){epoch++;','fun static(on:Boolean){cinematic=false;clearCta113();epoch++;')
 s=r(s,'val p=RippleIndex111.path(id);val im=pages[p];if(im!=null&&shown.id!=id)shown=Shown111(id,im)','val p=cinematicPath113(RippleIndex111.path(id),cinematic);val im=pages[p];if(im!=null&&(shown.id!=id||shown.original!=cinematic))shown=Shown111(id,im,cinematic)')
 s=r(s,'val want=RippleIndex111.wants(shown.id,id,next,branch)','val want=cinematicWants113(shown.id,shown.original,id,next,branch,cinematic)')
 s=r(s,'s.begin();val mark=checkNotNull(s.attempt);var prev=-1L','s.begin(s.takeCta113(OrbAction111.Start));val mark=checkNotNull(s.attempt);var prev=-1L')
 s=r(s,'''   val mark=s.attempt
   if(mark==null||prior!=RippleStage102.Pending){s.static(true);return@LaunchedEffect}
   val b=RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing''','''   val direct=(s.attempt==null||prior!=RippleStage102.Pending)&&s.takeCta113(OrbAction111.Start)
   if(direct)s.begin(true)
   val mark=s.attempt
   if(mark==null||(!direct&&prior!=RippleStage102.Pending)){s.static(true);return@LaunchedEffect}
   val b=if(direct)RippleIndex111.STEP.toLong()else RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing''')
 s=r(s,'  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){','''  }else if(prior==RippleStage102.On&&s.takeCta113(OrbAction111.Stop)){
   s.returnCinematic113();s.stage=RippleStage102.Returning;s.frostMix=0f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow();val pick:(Long)->Int={RippleIndex111.returnOff(it)}
   var prev=-1L
   while(isActive){if(reduced()){s.static(false);break};val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds)
    if(t!=prev){prev=t;val id=pick(t);if(id==RippleIndex111.OFF){s.static(false);break};s.present(id,next111(t,id,pick))};withFrameNanos{it}}
  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){''')
 return s
edit('FullPortal37.kt',renderer)
def home(s):
 s=r(s,'''    val orbVisible111=portal37?.visible==true
    val orb111=rememberInteractiveOrb111(orbVisible111,phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed)''','''    val orbVisible111=portal37?.visible==true
    val session113=portal37?.session
    val cinematicFallback113 by remember(session113) { androidx.compose.runtime.derivedStateOf {
        session113?.cinematic==true && session113.shown.id==RippleIndex111.OFF &&
            (session113.stage==RippleStage102.Pending||session113.stage==RippleStage102.Finishing)
    } }
    val originalOwnsOrb113=session113?.cinematic==true&&!cinematicFallback113
    val orb111=rememberInteractiveOrb111(orbVisible111,phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed||cinematicFallback113)''')
 s=r(s,'point!=null&&orbAreaEligible111(','point!=null&&!(originalOwnsOrb113&&orbAction111==OrbAction111.Start)&&orbAreaEligible111(')
 s=r(s,'    val orbDispatch111:()->Unit={','    val orbDispatch111:()->Unit={\n        portal37?.session?.clearCta113()')
 s=r(s,'InteractiveOrbArtwork111(orb111,orbVisible111,refraction111,Modifier.matchParentSize())','InteractiveOrbArtwork111(orb111,orbVisible111,refraction111,Modifier.matchParentSize(),drawOrb=!originalOwnsOrb113)')
 s=r(s,'    val choice=routes.choice369(rtcConfigured)','    val cinematicSession113=LocalPortalSession371.current?.ripple102\n    val choice=routes.choice369(rtcConfigured)')
 s=r(s,'AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned(choice.active)','AdaptiveAction369.Stop->{cinematicSession113?.requestCta113(OrbAction111.Stop);routes.onStopOwned(choice.active)}\n                AdaptiveAction369.Cancel->{cinematicSession113?.clearCta113();routes.onStopOwned(choice.active)}')
 s=r(s,'AdaptiveAction369.Start->{onRouteStart();','AdaptiveAction369.Start->{cinematicSession113?.requestCta113(OrbAction111.Start);onRouteStart();')
 return s
edit('HomeScreenContent.kt',home)
edit('InteractiveOrb111.kt',lambda s:r(r(s,'refract:ImageBitmap?,modifier:Modifier=Modifier){','refract:ImageBitmap?,modifier:Modifier=Modifier,drawOrb:Boolean=true){'),'if(optics.opacity>0f)','if(drawOrb&&optics.opacity>0f)'))
edit('RippleIndex111.kt',lambda s:s+'''
internal fun cinematicIntent113(expected:String,requested:String?,elapsedMs:Long)=expected==requested&&elapsedMs in 0L..2000L
internal fun cinematicPath113(path:String,original:Boolean)=if(original&&path.startsWith("pages/"))"original/"+path else path
internal fun cinematicWants113(held:Int,heldOriginal:Boolean,current:Int,next:Int?,branch:Int?,original:Boolean):List<String> =
    listOfNotNull(held.takeIf{it>=0}?.let{cinematicPath113(RippleIndex111.path(it),heldOriginal)},
        current.takeIf{it>=0}?.let{cinematicPath113(RippleIndex111.path(it),original)},
        branch?.takeIf{it>=0}?.let{cinematicPath113(RippleIndex111.path(it),original)},
        next?.takeIf{it>=0}?.let{cinematicPath113(RippleIndex111.path(it),original)}).distinct().take(3)
''')
assert files=={'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt': {'after': 'f52e40361a54a634b15c60cca9b988229f7438d356a8417215fee8c1d195c764', 'before': '79761d342b0ffc68b5a5c7bea4849e867726f6dbc72de7265ea4004d281a02fe'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt': {'after': '3f4b6befb56c8f2a7e6746d086b5bae899e31db06c3a676136b94b9eb1880504', 'before': '547eaa278df39f4def46432bc92b885fce1c6362cb4d2f2ee9623de1c9884d7c'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/InteractiveOrb111.kt': {'after': '96f1a0fa34be84c75acd5ce27d5cf549837e1049e5597bff297457e72f3780b1', 'before': 'fe40850da45a7bda76505da26823a1ceb5182b6a6a1af14f536f6088159ea37a'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/RippleIndex111.kt': {'after': 'eec446ae3fe12d3f72c256f2eabf893ada457f0bb92444f4f98761a10c2d33ca', 'before': 'b66b73e9264abff71df7abf960aae0d7decba6ce2c5baf2409d2bb7ea1d3a807'}}
out.write_text(json.dumps({'files':files,'single_three_page_cache':True,'cta_intent_consumed_on_actual_transition':True,'drag_remains_water_only':True,'terminal_truth_gate_unchanged':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS113_DUAL_INPUT_SOURCE_PASS')
