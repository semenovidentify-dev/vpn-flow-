private const val BASE111="files/optical_ripple111/"
internal data class Shown111(val id:Int,val image:ImageBitmap?=null)
@Stable internal class RippleSession101 {
 var stage by mutableStateOf(RippleStage102.Off)
 var off by mutableStateOf<ImageBitmap?>(null);var on by mutableStateOf<ImageBitmap?>(null)
 var offFrost by mutableStateOf<ImageBitmap?>(null);var onFrost by mutableStateOf<ImageBitmap?>(null)
 var shown by mutableStateOf(Shown111(RippleIndex111.OFF)); private set
 var wanted by mutableStateOf<List<String>>(emptyList());private set
 var frostMix by mutableFloatStateOf(0f); var returnAlpha by mutableFloatStateOf(1f)
 // Only main dispatcher reads/writes; no image retained outside cache/shown.
 private val pages=mutableMapOf<String,ImageBitmap>()
 var epoch=0L;private set
 var attempt:kotlin.time.TimeMark?=null
 fun clearPages(){wanted=emptyList();pages.clear()}
 fun wantedClearForReturn111(){wanted=emptyList();pages.clear()}
 fun hideTransient(){epoch++;attempt=null;shown=Shown111(RippleIndex111.OFF);stage=RippleStage102.Off;frostMix=0f;returnAlpha=1f;clearPages()}
 fun begin(){hideTransient();attempt=TimeSource.Monotonic.markNow();stage=RippleStage102.Pending}
 fun static(on:Boolean){epoch++;attempt=null;shown=Shown111(if(on)RippleIndex111.ON else RippleIndex111.OFF);stage=if(on)RippleStage102.On else RippleStage102.Off;frostMix=if(on)1f else 0f;returnAlpha=1f;clearPages()}
 fun present(id:Int,next:Int?,branch:Int?=null){
  if(id<0){if(shown.id!=id)shown=Shown111(id);clearPages();return}
  val p=RippleIndex111.path(id);val im=pages[p];if(im!=null&&shown.id!=id)shown=Shown111(id,im)
  // Hold old displayed page on a miss, but it counts toward three slots.
  val want=RippleIndex111.wants(shown.id,id,next,branch)
  pages.keys.retainAll(want.toSet());if(wanted!=want)wanted=want
 }
 suspend fun loadWanted(paths:List<String>){val owner=epoch
  for(path in paths){
   if(epoch!=owner||path !in wanted)return
   if(path in pages)continue
   val image=load111(path,1288,1924)?:continue
   if(epoch==owner&&path in wanted){pages.keys.retainAll(wanted.toSet());check(pages.size<3);pages[path]=image}
  }
 }
}
internal data class FullPortal37(val actual:RingMode37,val session:RippleSession101,val visible:Boolean)
@OptIn(ExperimentalResourceApi::class)
private suspend fun load111(name:String,width:Int,height:Int):ImageBitmap?=withContext(Dispatchers.Default){try{Res.readBytes(BASE111+name).decodeToImageBitmap().takeIf{it.width==width&&it.height==height}}catch(c:CancellationException){throw c}catch(_:Exception){null}}
private fun next111(t:Long,id:Int,pick:(Long)->Int):Int? {if(id<0)return null;val p=RippleIndex111.path(id);for(d in 1..4){val n=pick(t+d);if(n>=0&&RippleIndex111.path(n)!=p)return n};return null}
@Composable internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {
 val lifecycleState by LocalLifecycleOwner.current.lifecycle.currentStateFlow.collectAsState()
 val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
 val fallback=remember{RippleSession101()};val s=LocalPortalSession371.current?.ripple102?:fallback
 val actual=ringMode37(when(phase){ObhodusPhase.Disconnected->RingPhase37.Idle;ObhodusPhase.Connecting->RingPhase37.Connecting;ObhodusPhase.Reconnecting->RingPhase37.Reconnecting;ObhodusPhase.Connected->RingPhase37.Connected;ObhodusPhase.Stopping->RingPhase37.Stopping;ObhodusPhase.Failed->RingPhase37.Failed},blocked,globallyConfirmed)
 DisposableEffect(s){onDispose{s.hideTransient()}}
 LaunchedEffect(s,visible){if(visible){
  if(s.off==null)s.off=load111("static/off.webp",720,1616)
  if(s.on==null)s.on=load111("static/on.webp",720,1616)
  if(s.offFrost==null)s.offFrost=load111("static/off-frost.webp",108,242)
  if(s.onFrost==null)s.onFrost=load111("static/on-frost.webp",108,242)
 }}
 LaunchedEffect(s,visible){if(visible)snapshotFlow{s.wanted}.collectLatest{s.loadWanted(it)}}
 LaunchedEffect(s,actual,visible){
  val duration=coroutineContext[MotionDurationScale];fun reduced()=(duration?.scaleFactor?:1f)<=0f
  val proof=actual==RingMode37.On
  if(!visible||reduced()){s.static(proof);return@LaunchedEffect}
  val prior=s.stage
  if(actual==RingMode37.Pending){
   s.begin();val mark=checkNotNull(s.attempt);var prev=-1L
   while(isActive){
    if(reduced()){s.static(false);break}
    val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(t!=prev){prev=t;val id=RippleIndex111.waiting(t);s.present(id,next111(t,id,RippleIndex111::waiting))}
    withFrameNanos{it}
   }
  }else if(proof){
   val mark=s.attempt
   if(mark==null||prior!=RippleStage102.Pending){s.static(true);return@LaunchedEffect}
   val b=RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Finishing
   val pick:(Long)->Int={RippleIndex111.position(it,b,true,false)}
   var prev=-1L
   while(isActive){
    if(reduced()){s.static(true);break}
    val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds)
    if(t!=prev){prev=t;val id=pick(t);if(id==RippleIndex111.ON){s.static(true);break};s.present(id,next111(t,id,pick),if(t<b)pick(b)else null);s.frostMix=((t-b).toFloat()/(RippleIndex111.FORK+RippleIndex111.TAIL)).coerceIn(0f,1f)}
    withFrameNanos{it}
   }
  }else if(prior==RippleStage102.Pending&&s.attempt!=null){
   val mark=checkNotNull(s.attempt);val b=RippleIndex111.gate(mark.elapsedNow().inWholeNanoseconds);s.stage=RippleStage102.Returning
   val pick:(Long)->Int={RippleIndex111.position(it,b,false,true)};var prev=-1L
   while(isActive){
    if(reduced()){s.static(false);break}
    val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(t!=prev){prev=t;val id=pick(t);if(id==RippleIndex111.OFF){s.static(false);break};s.present(id,next111(t,id,pick),if(t<b)pick(b)else null)}
    withFrameNanos{it}
   }
  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){
   // Proof loss: immediately neutralize in Canvas, keep last geometry,
   // finite 240ms return. No jumping to an unrelated old finish branch.
   s.stage=RippleStage102.Returning;s.frostMix=0f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow();var prev=-1L
   while(isActive){val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(reduced()||t>=8){s.static(false);break};if(t!=prev){prev=t;s.returnAlpha=1f-t/8f};withFrameNanos{it}}
  }else s.static(false)
 }
 return FullPortal37(actual,s,visible)
}
private const val RippleW101=432f;private const val RippleH101=970f
private val RippleFullSize101=Size(432f,970f);private val RippleFullInt111=IntSize(432,970)
private val RippleStripOffset101=IntOffset(0,116);private val RippleStripSize101=IntSize(432,647)
private val RipplePearl101=Brush.verticalGradient(listOf(Color(0xFFE5E8EA),Color(0xFFE0E3E5)),startY=0f,endY=970f)
private val RippleNeutralFilter102=ColorFilter.colorMatrix(ColorMatrix().apply{setToSaturation(0f)})
private fun DrawScope.registeredFull37(width:Float,height:Float,offset:Offset=Offset.Zero,block:DrawScope.()->Unit){val f=maxOf(width/RippleW101,height/RippleH101);if(f<=0)return;translate((width-RippleW101*f)/2+offset.x,(height-RippleH101*f)/2+offset.y){scale(f,f,pivot=Offset.Zero){block()}}}
private fun DrawScope.full111(bitmap:ImageBitmap?,alpha:Float=1f,neutral:Boolean=false){if(bitmap!=null&&alpha>0)drawImage(bitmap,dstSize=RippleFullInt111,alpha=alpha,filterQuality=FilterQuality.Medium,colorFilter=if(neutral)RippleNeutralFilter102 else null)}
@Composable internal fun FullPortalArtwork37(portal:FullPortal37,modifier:Modifier=Modifier){Canvas(modifier){registeredFull37(size.width,size.height){
 val s=portal.session;val proof=portal.actual==RingMode37.On
 drawRect(RipplePearl101,size=RippleFullSize101);full111(s.off)
 if(!portal.visible){if(proof)full111(s.on);return@registeredFull37}
 val shown=s.shown;val neutral=!proof&&(shown.id==RippleIndex111.ON||s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On||s.stage==RippleStage102.Returning)
 when(shown.id){RippleIndex111.OFF->Unit;RippleIndex111.ON->full111(s.on,s.returnAlpha,neutral);else->shown.image?.let{im->
 drawImage(im,srcOffset=IntOffset(RippleIndex111.left(shown.id),RippleIndex111.top(shown.id)),srcSize=IntSize(640,958),dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,alpha=s.returnAlpha,filterQuality=FilterQuality.Medium,colorFilter=if(neutral)RippleNeutralFilter102 else null)
 }}
}}}
internal fun Modifier.capturePortalBounds37(state:MutableState<Rect?>):Modifier=onGloballyPositioned{c->val p=c.positionInRoot();state.value=Rect(p.x,p.y,p.x+c.size.width,p.y+c.size.height)}
@Composable internal fun PortalFrost37(portal:FullPortal37,root:State<Rect?>,card:State<Rect?>,modifier:Modifier=Modifier){Canvas(modifier){val a=root.value?:return@Canvas;val b=card.value?:return@Canvas;registeredFull37(a.width,a.height,Offset(a.left-b.left,a.top-b.top)){
 val s=portal.session;drawRect(RipplePearl101,size=RippleFullSize101);val mix=if(portal.actual!=RingMode37.On)0f else if(!portal.visible)1f else s.frostMix
 full111(s.offFrost);if(mix>0)full111(s.onFrost,mix)
}}}
