package org.olcbox.app.ui.features.home

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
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

@Stable
internal class RippleSession101 {
    var stage by mutableStateOf(RippleStage101.Off)
    var pendingMs by mutableFloatStateOf(0f)
    var finishMs by mutableFloatStateOf(0f)
    var startPendingMs=0f
    var off by mutableStateOf<ImageBitmap?>(null)
    var on by mutableStateOf<ImageBitmap?>(null)
    var offFrost by mutableStateOf<ImageBitmap?>(null)
    var onFrost by mutableStateOf<ImageBitmap?>(null)
    var pendingAtlas by mutableStateOf<ImageBitmap?>(null)
    var finishAtlas by mutableStateOf<ImageBitmap?>(null)
}
internal data class FullPortal37(val actual:RingMode37,val session:RippleSession101,val visible:Boolean)

@OptIn(ExperimentalResourceApi::class)
private suspend fun loadRipple101(name:String,width:Int,height:Int):ImageBitmap?=withContext(Dispatchers.Default) {
    // No UI-thread bitmap decode, global image cache, or video player. Failed
    // asset decode stays on the truthful static backdrop, never the old art.
    try{
        Res.readBytes("files/optical_ripple/"+name+".webp").decodeToImageBitmap()
            .takeIf{it.width==width&&it.height==height}
    }catch(c:CancellationException){throw c}catch(e:Exception){null}
}

@Composable
internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {
    val lifecycleState by LocalLifecycleOwner.current.lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    val session=remember{RippleSession101()}
    val actual=ringMode37(when(phase){
        ObhodusPhase.Disconnected->RingPhase37.Idle
        ObhodusPhase.Connecting->RingPhase37.Connecting
        ObhodusPhase.Reconnecting->RingPhase37.Reconnecting
        ObhodusPhase.Connected->RingPhase37.Connected
        ObhodusPhase.Stopping->RingPhase37.Stopping
        ObhodusPhase.Failed->RingPhase37.Failed
    },blocked,globallyConfirmed)
    LaunchedEffect(session){
        // Stable strips are tiny; prefetch both on a background dispatcher.
        session.off=loadRipple101("off-strip",432,647)
        session.on=loadRipple101("on-strip",432,647)
        session.offFrost=loadRipple101("off-frost",108,242)
        session.onFrost=loadRipple101("on-frost",108,242)
    }
    val needAtlases=rippleNeedAtlases101(visible,session.stage)
    LaunchedEffect(session,needAtlases){
        if(!needAtlases){
            session.pendingAtlas=null;session.finishAtlas=null
        }else{
            // The finish buffer is preloaded only during a visible pending
            // attempt; if proof wins the decode race, use stable ON, not a stall.
            session.pendingAtlas=loadRipple101("pending-atlas",1536,2875)
            session.finishAtlas=loadRipple101("finish-atlas",1536,1725)
        }
    }
    LaunchedEffect(session,actual,visible){
        val reduce=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
        val oldStage=session.stage
        val ready=session.pendingAtlas!=null&&session.finishAtlas!=null
        if(actual==RingMode37.On&&oldStage==RippleStage101.Pending)session.startPendingMs=session.pendingMs
        session.finishMs=0f
        if(actual!=RingMode37.On)session.pendingMs=0f
        session.stage=rippleStage101(actual,oldStage,visible,reduce,ready)
        if(session.stage==RippleStage101.Pending){
            // Wait for either decoded images or a phase/visibility cancellation.
            // No frame scheduling before the first optical texture is ready.
            snapshotFlow{session.pendingAtlas}.first{it!=null}
            val started=TimeSource.Monotonic.markNow()
            while(isActive&&session.stage==RippleStage101.Pending){
                if((coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){
                    session.stage=RippleStage101.PendingStill;break
                }
                // modulo keeps long LTE attempts bounded and float precision
                // stable; 30Hz sampling interpolates the 12-sample atlas.
                val ms=started.elapsedNow().inWholeMilliseconds
                val cycle=RipplePendingFrames101*RippleSampleMillis101
                // Keep the first 200ms for a smooth OFF-to-pending blend.
                session.pendingMs=if(ms<200L)ms.toFloat() else
                    200f+(ms.toDouble()%cycle.toDouble()).toFloat()
                delay(33L)
            }
        }else if(session.stage==RippleStage101.Finishing){
            val started=TimeSource.Monotonic.markNow()
            while(isActive&&session.stage==RippleStage101.Finishing){
                if((coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f)break
                val ms=started.elapsedNow().inWholeMilliseconds.toFloat()
                session.finishMs=ms.coerceAtMost(RippleFinishMillis101)
                if(ms>=RippleFinishMillis101)break
                delay(33L)
            }
            session.finishMs=RippleFinishMillis101
            session.stage=RippleStage101.On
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
private val RippleLimeFallback101=Brush.radialGradient(
    listOf(Color(0xFFD7FF3E),Color.Transparent),center=Offset(216f,425f),radius=265f)

private fun DrawScope.registeredFull37(width:Float,height:Float,offset:Offset=Offset.Zero,block:DrawScope.()->Unit){
    val factor=maxOf(width/RippleW101,height/RippleH101)
    if(factor<=0f)return
    val x=(width-RippleW101*factor)/2f+offset.x
    val y=(height-RippleH101*factor)/2f+offset.y
    translate(x,y){scale(factor,factor,pivot=Offset.Zero){block()}}
}
private fun DrawScope.strip101(image:ImageBitmap?,alpha:Float=1f){
    if(image!=null&&alpha>0f)drawImage(image,dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,
        alpha=alpha,filterQuality=FilterQuality.Low)
}
private fun DrawScope.rippleTile101(atlas:ImageBitmap,index:Int,alpha:Float){
    if(alpha<=0f)return
    drawImage(atlas,srcOffset=IntOffset((index%4)*384,(index/4)*575),srcSize=IntSize(384,575),
        dstOffset=RippleStripOffset101,dstSize=RippleStripSize101,alpha=alpha,filterQuality=FilterQuality.Low)
}
private fun DrawScope.ripplePair101(atlas:ImageBitmap,sample:RippleFrame101,alpha:Float=1f){
    if(alpha>=1f){rippleTile101(atlas,sample.first,1f);rippleTile101(atlas,sample.second,sample.alpha)}
    else {
        // Alpha-over weights sum to the requested optical layer opacity.
        val next=alpha*sample.alpha
        rippleTile101(atlas,sample.first,if(next<1f)alpha*(1f-sample.alpha)/(1f-next)else 0f)
        rippleTile101(atlas,sample.second,next)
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
private fun DrawScope.staticOn101(session:RippleSession101){
    session.on?.let{strip101(it)}?:drawRect(RippleLimeFallback101,size=RippleFullSize101)
}

@Composable
internal fun FullPortalArtwork37(portal:FullPortal37,modifier:Modifier=Modifier){
    Canvas(modifier){
        registeredFull37(size.width,size.height){
            val s=portal.session
            drawRect(RipplePearl101,size=RippleFullSize101)
            // Hard gate on actual state before consulting any decorative state.
            // Cancellation/failure/stopping cannot retain a single green frame.
            if(portal.actual==RingMode37.Off){strip101(s.off);return@registeredFull37}
            if(portal.actual==RingMode37.Pending){
                if(portal.visible&&s.stage==RippleStage101.Pending)pendingArt101(s,s.pendingMs)
                else strip101(s.off)
                return@registeredFull37
            }
            check(rippleMayShowLime101(portal.actual))
            if(!portal.visible){staticOn101(s);return@registeredFull37}
            when(s.stage){
                RippleStage101.Pending -> pendingArt101(s,s.pendingMs)
                RippleStage101.Finishing -> {
                    val atlas=s.finishAtlas
                    val ms=s.finishMs
                    if(atlas==null){staticOn101(s);return@registeredFull37}
                    if(ms<RippleIntroMillis101){
                        pendingArt101(s,s.startPendingMs)
                        rippleTile101(atlas,0,rippleEase101(ms/RippleIntroMillis101))
                    }else {
                        ripplePair101(atlas,rippleFinishSample101(ms))
                        if(ms>=RippleIntroMillis101+RipplePropagationMillis101)
                            strip101(s.on,rippleFinishBlend101(ms))
                    }
                }
                else -> staticOn101(s)
            }
        }
    }
}

internal fun Modifier.capturePortalBounds37(state:MutableState<Rect?>):Modifier=onGloballyPositioned{c->
    val origin=c.positionInRoot()
    state.value=Rect(origin.x,origin.y,origin.x+c.size.width,origin.y+c.size.height)
}

/** The optical pool is absent below the panel in regular portrait layouts.
 * A small aligned frost still handles compact/large-font overlap. It never
 * reads the pending clock or performs real-time blur/decode. */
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
                s.stage==RippleStage101.Finishing->rippleFrostBlend101(s.finishMs)
                s.stage==RippleStage101.Pending->0f
                else->1f
            }
            if(mix<1f)s.offFrost?.let{drawImage(it,dstSize=RippleFrostSize101,filterQuality=FilterQuality.Low)}
            if(mix>0f)s.onFrost?.let{drawImage(it,dstSize=RippleFrostSize101,alpha=mix,filterQuality=FilterQuality.Low)}
        }
    }
}
