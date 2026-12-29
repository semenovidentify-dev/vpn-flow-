package org.olcbox.app.ui.features.home

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.*
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import kotlin.coroutines.coroutineContext
import kotlin.time.TimeSource
import multiplatform_app.sharedui.generated.resources.Res
import org.jetbrains.compose.resources.ExperimentalResourceApi
import org.jetbrains.compose.resources.decodeToImageBitmap

// Kept for the earlier root-owned portal session ABI; the ripple does not run
// the legacy arc, or load any legacy feline artwork.
@Stable
internal class RingMotionSession37 {
    var observation by mutableStateOf(RingObservation37())
        private set
    var activityPhase378 by mutableFloatStateOf(0f)
        private set
    var finishProgress378 by mutableFloatStateOf(0f)
        private set
    var velocity378=0f
        private set
    private var epoch=0L
    fun begin(mode:RingMode37,reduce:Boolean,visible:Boolean):Long {
        val old=observation
        observation=ringObserve37(old,mode,reduce,visible)
        val finishing=mode==RingMode37.On&&old.mode==RingMode37.Pending&&
            visible&&!reduce&&observation.angle<360f
        finishProgress378=if(mode==RingMode37.On&&observation.angle>=360f)1f else 0f
        if(!finishing){activityPhase378=0f;velocity378=0f}
        return ++epoch
    }
    fun owns(token:Long)=epoch==token
    fun hide() {
        ++epoch
        activityPhase378=0f;velocity378=0f
        if(observation.mode==RingMode37.On){
            observation=RingObservation37(RingMode37.On,360f)
            finishProgress378=1f
        }else finishProgress378=0f
    }
    fun pending378(token:Long,value:Float,velocity:Float){
        if(owns(token)&&observation.mode==RingMode37.Pending){
            observation=RingObservation37(RingMode37.Pending,value.coerceIn(0f,RingPartialDegrees37))
            velocity378=velocity
        }
    }
    fun activity378(token:Long,value:Float){
        if(owns(token)&&observation.mode==RingMode37.Pending)activityPhase378=portalPhase378(value)
    }
    fun finish378(token:Long,value:Float,progress:Float,phase:Float){
        if(owns(token)&&observation.mode==RingMode37.On){
            observation=RingObservation37(RingMode37.On,value.coerceIn(0f,360f))
            finishProgress378=progress.coerceIn(0f,1f)
            activityPhase378=portalPhase378(phase)
            velocity378=0f
        }
    }
}

internal data class RipplePose102(val stage:RippleStage102,val pendingMs:Float,val finishMs:Float,
    val startPendingMs:Float,val onBlendFromPending:Boolean,val onBlendMs:Float)

@Stable
internal class RippleSession101 {
    var stage by mutableStateOf(RippleStage102.Off)
    var pendingMs by mutableFloatStateOf(0f)
    var finishMs by mutableFloatStateOf(0f)
    var returnMs by mutableFloatStateOf(0f)
    var onBlendMs by mutableFloatStateOf(0f)
    var startPendingMs=0f
    var onBlendFromPending=false
    var returnPose=RipplePose102(RippleStage102.Off,0f,0f,0f,false,0f)
    var off by mutableStateOf<ImageBitmap?>(null)
    var on by mutableStateOf<ImageBitmap?>(null)
    var offFrost by mutableStateOf<ImageBitmap?>(null)
    var onFrost by mutableStateOf<ImageBitmap?>(null)
    var pendingAtlas by mutableStateOf<ImageBitmap?>(null)
    var finishAtlas by mutableStateOf<ImageBitmap?>(null)
    fun pose()=RipplePose102(stage,pendingMs,finishMs,startPendingMs,onBlendFromPending,onBlendMs)
    fun hideTransient(){
        Snapshot.withMutableSnapshot{
            stage=RippleStage102.Off;pendingMs=0f;finishMs=0f;returnMs=0f;onBlendMs=0f
            pendingAtlas=null;finishAtlas=null
        }
        returnPose=RipplePose102(RippleStage102.Off,0f,0f,0f,false,0f)
        onBlendFromPending=false;startPendingMs=0f
    }
}
internal data class FullPortal37(val actual:RingMode37,val session:RippleSession101,val visible:Boolean)

@OptIn(ExperimentalResourceApi::class)
private suspend fun loadRipple101(name:String,width:Int,height:Int):ImageBitmap?=withContext(Dispatchers.Default) {
    try{
        Res.readBytes("files/optical_ripple/"+name+".webp").decodeToImageBitmap()
            .takeIf{it.width==width&&it.height==height}
    }catch(c:CancellationException){throw c}catch(e:Exception){null}
}

@Composable
internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {
    val lifecycleState by LocalLifecycleOwner.current.lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    val fallback=remember{RippleSession101()}
    // Hold only the four small stable textures in the existing root portal
    // session across a Home re-entry. Atlas memory remains strictly transient.
    val session=LocalPortalSession371.current?.ripple102?:fallback
    val actual=ringMode37(when(phase){
        ObhodusPhase.Disconnected->RingPhase37.Idle
        ObhodusPhase.Connecting->RingPhase37.Connecting
        ObhodusPhase.Reconnecting->RingPhase37.Reconnecting
        ObhodusPhase.Connected->RingPhase37.Connected
        ObhodusPhase.Stopping->RingPhase37.Stopping
        ObhodusPhase.Failed->RingPhase37.Failed
    },blocked,globallyConfirmed)
    DisposableEffect(session){onDispose{session.hideTransient()}}
    LaunchedEffect(session){
        if(session.off==null)session.off=loadRipple101("off-strip",720,1078)
        if(session.on==null)session.on=loadRipple101("on-strip",720,1078)
        if(session.offFrost==null)session.offFrost=loadRipple101("off-frost",108,242)
        if(session.onFrost==null)session.onFrost=loadRipple101("on-frost",108,242)
    }
    val needAtlases=rippleNeedsAtlas102(visible,session.stage,session.returnPose.stage,
        if(session.stage==RippleStage102.Returning)session.returnPose.onBlendFromPending else session.onBlendFromPending)
    LaunchedEffect(session,needAtlases){
        if(!needAtlases){
            session.pendingAtlas=null;session.finishAtlas=null
        }else{
            if(session.pendingAtlas==null)session.pendingAtlas=loadRipple101("pending-atlas",3840,2874)
            if(session.finishAtlas==null)session.finishAtlas=loadRipple101("finish-atlas",3840,1916)
        }
    }
    LaunchedEffect(session,actual,visible){
        val durationScale=coroutineContext[MotionDurationScale]
        fun reduced()=(durationScale?.scaleFactor?:1f)<=0f
        val oldStage=session.stage
        val ready=session.pendingAtlas!=null&&session.finishAtlas!=null
        var next=rippleNext102(actual,oldStage,visible,reduced(),ready)
        if(next==RippleStage102.Returning){
            if(oldStage!=RippleStage102.Returning){
                session.returnPose=session.pose()
                Snapshot.withMutableSnapshot{session.returnMs=0f;session.stage=RippleStage102.Returning}
            }
            val start=session.returnMs
            val clock=TimeSource.Monotonic.markNow()
            while(isActive&&session.stage==RippleStage102.Returning&&!reduced()){
                val ms=start+clock.elapsedNow().inWholeMilliseconds.toFloat()
                session.returnMs=ms.coerceAtMost(RippleReturnMillis102)
                if(ms>=RippleReturnMillis102)break
                delay(33L)
            }
            // The silver return is finished before a fast repeated start or
            // proof takes over. The real status/CTA is never delayed.
            session.returnMs=RippleReturnMillis102
            next=if(reduced())rippleNext102(actual,RippleStage102.Off,visible,true,ready)else rippleAfterReturn102(actual)
        }
        if(next==RippleStage102.Finishing||next==RippleStage102.OnBlend){
            session.startPendingMs=session.pendingMs
            session.onBlendFromPending=oldStage==RippleStage102.Pending
        }
        Snapshot.withMutableSnapshot{
            if(next==RippleStage102.Pending)session.pendingMs=0f
            if(next==RippleStage102.Finishing)session.finishMs=0f
            if(next==RippleStage102.OnBlend)session.onBlendMs=0f
            session.stage=next
        }
        if(next==RippleStage102.Pending){
            snapshotFlow{session.pendingAtlas}.first{it!=null}
            val started=TimeSource.Monotonic.markNow()
            while(isActive&&session.stage==RippleStage102.Pending){
                if(reduced()){session.stage=RippleStage102.PendingStill;break}
                val ms=started.elapsedNow().inWholeMilliseconds
                val cycle=RipplePendingFrames101*RippleSampleMillis101
                session.pendingMs=if(ms<200L)ms.toFloat() else 200f+(ms.toDouble()%cycle.toDouble()).toFloat()
                delay(33L)
            }
        }else if(next==RippleStage102.Finishing||next==RippleStage102.OnBlend){
            // A very fast confirmation may win the atlas decode race. Blend
            // the displayed silver texture into the real ON strip, never a
            // temporary radial painter or blank white fallback.
            if(next==RippleStage102.OnBlend)snapshotFlow{session.on}.first{it!=null}
            val clock=TimeSource.Monotonic.markNow()
            val duration=if(next==RippleStage102.Finishing)RippleFinishMillis101 else RippleOnBlendMillis102
            while(isActive&&session.stage==next){
                if(reduced())break
                val ms=clock.elapsedNow().inWholeMilliseconds.toFloat().coerceAtMost(duration)
                if(next==RippleStage102.Finishing)session.finishMs=ms else session.onBlendMs=ms
                if(ms>=duration)break
                delay(33L)
            }
            Snapshot.withMutableSnapshot{session.finishMs=RippleFinishMillis101;session.onBlendMs=RippleOnBlendMillis102;session.stage=RippleStage102.On}
        }
    }
    return FullPortal37(actual,session,visible)
}

private const val RippleW101=432f
private const val RippleH101=970f
private val RippleFullSize101=Size(RippleW101,RippleH101)
private val RippleStripOffset101=IntOffset(0,116)
private val RippleStripSize101=IntSize(432,647)
private val RippleFrostSize101=IntSize(432,970)
private val RipplePearl101=Brush.verticalGradient(
    listOf(Color(0xFFE5E8EA),Color(0xFFE0E3E5)),startY=0f,endY=RippleH101)
private val RippleNeutralFilter102=ColorFilter.colorMatrix(ColorMatrix().apply{setToSaturation(0f)})

private fun DrawScope.registeredFull37(width:Float,height:Float,offset:Offset=Offset.Zero,block:DrawScope.()->Unit){
    val factor=maxOf(width/RippleW101,height/RippleH101)
    if(factor<=0f)return
    val x=(width-RippleW101*factor)/2f+offset.x
    val y=(height-RippleH101*factor)/2f+offset.y
    translate(x,y){scale(factor,factor,pivot=Offset.Zero){block()}}
}
private fun DrawScope.strip101(image:ImageBitmap?,alpha:Float=1f,neutral:Boolean=false){
    if(image!=null&&alpha>0f)drawImage(image,dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,
        alpha=alpha,filterQuality=FilterQuality.Low,colorFilter=if(neutral)RippleNeutralFilter102 else null)
}
private fun DrawScope.rippleTile101(atlas:ImageBitmap,index:Int,alpha:Float,neutral:Boolean=false){
    if(alpha<=0f)return
    drawImage(atlas,srcOffset=IntOffset((index%6)*640,(index/6)*958),srcSize=IntSize(640,958),
        dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,alpha=alpha,filterQuality=FilterQuality.Low,
        colorFilter=if(neutral)RippleNeutralFilter102 else null)
}
private fun DrawScope.ripplePair101(atlas:ImageBitmap,sample:RippleFrame101,alpha:Float=1f,neutral:Boolean=false){
    if(alpha>=1f){rippleTile101(atlas,sample.first,1f,neutral);rippleTile101(atlas,sample.second,sample.alpha,neutral)}
    else {
        val next=alpha*sample.alpha
        rippleTile101(atlas,sample.first,if(next<1f)alpha*(1f-sample.alpha)/(1f-next)else 0f,neutral)
        rippleTile101(atlas,sample.second,next,neutral)
    }
}
private fun DrawScope.pendingArt101(session:RippleSession101,elapsed:Float){
    val atlas=session.pendingAtlas
    if(atlas==null||elapsed<200f)strip101(session.off)
    if(atlas!=null){
        val p=rippleSample101(if(elapsed<200f)elapsed else elapsed-200f,RipplePendingFrames101,true)
        ripplePair101(atlas,p,rippleEase101(elapsed/200f))
    }
}
private fun DrawScope.staticOn102(session:RippleSession101,neutral:Boolean=false){
    // Retain the same registered artwork if ON strip has not loaded yet.
    strip101(session.on?:session.off,neutral=neutral&&session.on!=null)
}
private fun DrawScope.drawPose102(s:RippleSession101,p:RipplePose102,neutral:Boolean){
    when(p.stage){
        RippleStage102.Off,RippleStage102.PendingStill->strip101(s.off)
        RippleStage102.Pending->pendingArt101(s,p.pendingMs)
        RippleStage102.Finishing->{
            val atlas=s.finishAtlas
            if(atlas==null){staticOn102(s,neutral);return}
            val ms=p.finishMs
            if(ms<RippleIntroMillis101){
                pendingArt101(s,p.startPendingMs)
                rippleTile101(atlas,0,rippleEase101(ms/RippleIntroMillis101),neutral)
            }else{
                ripplePair101(atlas,rippleFinishSample101(ms),neutral=neutral)
                if(ms>=RippleIntroMillis101+RipplePropagationMillis101)
                    strip101(s.on,rippleFinishBlend101(ms),neutral)
            }
        }
        RippleStage102.OnBlend->{
            if(p.onBlendFromPending)pendingArt101(s,p.startPendingMs)else strip101(s.off)
            strip101(s.on,rippleOnBlendAlpha102(p.onBlendMs),neutral)
        }
        RippleStage102.On->staticOn102(s,neutral)
        RippleStage102.Returning->{
            // The return pose is frozen and can never itself be Returning.
            // Neutralize chroma immediately when proof is no longer active;
            // dissolve the same optical geometry, not an empty screen.
            drawPose102(s,s.returnPose,true)
            strip101(s.off,rippleReturnAlpha102(s.returnMs))
        }
    }
}

@Composable
internal fun FullPortalArtwork37(portal:FullPortal37,modifier:Modifier=Modifier){
    Canvas(modifier){
        registeredFull37(size.width,size.height){
            val s=portal.session
            drawRect(RipplePearl101,size=RippleFullSize101)
            if(!portal.visible){
                if(rippleMayShowLime101(portal.actual))staticOn102(s)else strip101(s.off)
                return@registeredFull37
            }
            // Hard gate chroma on actual state even before the next effect
            // observes a stop/cancel/error. Keep the last optical geometry.
            val neutral=rippleNeutral102(portal.actual,s.stage)
            when(s.stage){
                RippleStage102.Off,RippleStage102.PendingStill->strip101(s.off)
                RippleStage102.Pending->pendingArt101(s,s.pendingMs)
                RippleStage102.On->staticOn102(s,neutral)
                RippleStage102.Returning->{
                    drawPose102(s,s.returnPose,true)
                    strip101(s.off,rippleReturnAlpha102(s.returnMs))
                }
                else->drawPose102(s,s.pose(),neutral)
            }
        }
    }
}

internal fun Modifier.capturePortalBounds37(state:MutableState<Rect?>):Modifier=onGloballyPositioned{c->
    val origin=c.positionInRoot()
    state.value=Rect(origin.x,origin.y,origin.x+c.size.width,origin.y+c.size.height)
}

@Composable
internal fun PortalFrost37(portal:FullPortal37,root:State<Rect?>,card:State<Rect?>,modifier:Modifier=Modifier){
    Canvas(modifier){
        val r=root.value?:return@Canvas;val c=card.value?:return@Canvas
        registeredFull37(r.width,r.height,Offset(r.left-c.left,r.top-c.top)){
            val s=portal.session
            drawRect(RipplePearl101,size=RippleFullSize101)
            val mix=when{
                !rippleMayShowLime101(portal.actual)->0f
                !portal.visible->1f
                s.stage==RippleStage102.Finishing->rippleFrostBlend101(s.finishMs)
                s.stage==RippleStage102.OnBlend->rippleOnBlendAlpha102(s.onBlendMs)
                s.stage==RippleStage102.On->1f
                else->0f
            }
            if(mix<1f)s.offFrost?.let{drawImage(it,dstSize=RippleFrostSize101,filterQuality=FilterQuality.Low)}
            if(mix>0f)s.onFrost?.let{drawImage(it,dstSize=RippleFrostSize101,alpha=mix,filterQuality=FilterQuality.Low)}
        }
    }
}
