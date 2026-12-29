package org.olcbox.app.ui.features.home

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.isActive
import kotlin.coroutines.coroutineContext
import kotlin.math.hypot
import kotlin.math.roundToInt
import multiplatform_app.sharedui.generated.resources.*
import org.jetbrains.compose.resources.imageResource

@Stable
internal class RingMotionSession37 {
    var observation by mutableStateOf(RingObservation37())
        private set
    var pulse by mutableFloatStateOf(1f)
        private set
    private var epoch=0L
    fun begin(mode:RingMode37,reduce:Boolean,visible:Boolean):Long {
        observation=ringObserve37(observation,mode,reduce,visible)
        pulse=1f
        return ++epoch
    }
    fun owns(token:Long)=epoch==token
    fun hide() {
        ++epoch
        pulse=1f
        if(observation.mode==RingMode37.On)observation=RingObservation37(RingMode37.On,360f)
    }
    fun angle(token:Long,value:Float){
        if(owns(token)&&observation.mode!=RingMode37.Off){
            val ceiling=if(observation.mode==RingMode37.On)360f else RingPartialDegrees37
            observation=RingObservation37(observation.mode,value.coerceIn(0f,ceiling))
        }
    }
    fun alpha(token:Long,value:Float){
        if(owns(token)&&observation.mode==RingMode37.Pending)pulse=value.coerceIn(RingPulseMinAlpha37,1f)
    }
}
internal data class FullPortal37(val actual:RingMode37,val session:RingMotionSession37,val visible:Boolean)

@Composable
internal fun rememberFullPortal37(phase:ObhodusPhase,blocked:Boolean,globallyConfirmed:Boolean):FullPortal37 {
    val lifecycleState by LocalLifecycleOwner.current.lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    val fallback=remember{RingMotionSession37()}
    val session=LocalPortalSession371.current?.ring37?:fallback
    val actual=ringMode37(when(phase){
        ObhodusPhase.Disconnected->RingPhase37.Idle
        ObhodusPhase.Connecting->RingPhase37.Connecting
        ObhodusPhase.Reconnecting->RingPhase37.Reconnecting
        ObhodusPhase.Connected->RingPhase37.Connected
        ObhodusPhase.Stopping->RingPhase37.Stopping
        ObhodusPhase.Failed->RingPhase37.Failed
    },blocked,globallyConfirmed)
    DisposableEffect(session){onDispose{session.hide()}}
    LaunchedEffect(session,actual,visible){
        val reduce=(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f
        val token=session.begin(actual,reduce,visible)
        if(ringMayFinish37(actual,visible,reduce,session.observation.angle)){
            Animatable(session.observation.angle).animateTo(360f,tween(RingConfirmedFinishMillis37,easing=FastOutSlowInEasing)){session.angle(token,value)}
            session.angle(token,360f)
            return@LaunchedEffect
        }
        if(!ringMayAnimate37(actual,visible,reduce))return@LaunchedEffect
        val angle=Animatable(session.observation.angle)
        val remaining=(1f-angle.value/RingPartialDegrees37).coerceIn(0f,1f)
        if(remaining>0f)angle.animateTo(RingPartialDegrees37,tween((RingSweepMillis37*remaining).roundToInt().coerceAtLeast(1),easing=LinearEasing)){session.angle(token,value)}
        session.angle(token,RingPartialDegrees37)
        val pulse=Animatable(1f)
        while(isActive&&session.owns(token)){
            if((coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){session.alpha(token,1f);break}
            pulse.animateTo(RingPulseMinAlpha37,tween(RingPulseHalfMillis37,easing=LinearEasing)){session.alpha(token,value)}
            pulse.animateTo(1f,tween(RingPulseHalfMillis37,easing=LinearEasing)){session.alpha(token,value)}
        }
    }
    return FullPortal37(actual,session,visible)
}

private const val FullArtWidth37=841f
private const val FullArtHeight37=1870f
private const val RingX37=422.90f
private const val RingY37=994.06f

/** Same cover transform for opaque art, glow mask, and pre-frosted patch. */
private fun DrawScope.registeredFull37(width:Float,height:Float,offset:Offset=Offset.Zero,block:DrawScope.()->Unit){
    val factor=maxOf(width/FullArtWidth37,height/FullArtHeight37)
    if(factor<=0f)return
    val x=(width-FullArtWidth37*factor)/2f+offset.x
    val y=(height-FullArtHeight37*factor)/2f+offset.y
    translate(x,y){scale(factor,factor,pivot=Offset.Zero){block()}}
}
private fun DrawScope.fullBase37(portal:FullPortal37,off:ImageBitmap,warm:ImageBitmap,on:ImageBitmap){
    val angle=ringDrawAngle37(portal.actual,portal.session.observation)
    if(portal.actual==RingMode37.Off)drawImage(off)
    else if(portal.actual==RingMode37.On&&angle>=360f)drawImage(on)
    else {
        val mix=(angle/RingPartialDegrees37).coerceIn(0f,1f)
        if(mix<=0f)drawImage(off)
        else if(mix>=1f)drawImage(warm)
        else {drawImage(off);drawImage(warm,alpha=mix)}
    }
}

@Composable
internal fun FullPortalArtwork37(portal:FullPortal37,modifier:Modifier=Modifier){
    val off=imageResource(Res.drawable.portal37_full_off)
    val warm=imageResource(Res.drawable.portal37_full_warm)
    val on=imageResource(Res.drawable.portal37_full_on)
    val glow=imageResource(Res.drawable.portal37_full_glow)
    Canvas(modifier){
        registeredFull37(size.width,size.height){
            fullBase37(portal,off,warm,on)
            // Cancel/error/stop/proof withdrawal hard-gates every draw, irrespective of old animation token.
            if(portal.actual!=RingMode37.Off){
                val angle=ringDrawAngle37(portal.actual,portal.session.observation)
                if(angle>0f&&angle<360f){
                    val r=hypot(maxOf(RingX37,FullArtWidth37-RingX37),maxOf(RingY37,FullArtHeight37-RingY37))+1f
                    val wedge=Path().apply{
                        moveTo(RingX37,RingY37)
                        arcTo(Rect(RingX37-r,RingY37-r,RingX37+r,RingY37+r),-90f,angle,false)
                        close()
                    }
                    val alpha=if(portal.visible&&portal.actual==RingMode37.Pending)portal.session.pulse else 1f
                    clipPath(wedge){drawImage(glow,alpha=alpha)}
                }
            }
        }
    }
}

internal fun Modifier.capturePortalBounds37(state:MutableState<Rect?>):Modifier=onGloballyPositioned{c->
    val origin=c.positionInRoot()
    state.value=Rect(origin.x,origin.y,origin.x+c.size.width,origin.y+c.size.height)
}

/** Fixed low-resolution local frost. Transform the same composition into the
 * clipped card, not a rescaled strip: exact scene-coordinate registration even
 * while scrolling. No real-time blur, no seam, no additional animation clock. */
@Composable
internal fun PortalFrost37(portal:FullPortal37,root:State<Rect?>,card:State<Rect?>,modifier:Modifier=Modifier){
    val off=imageResource(Res.drawable.portal37_frost_off)
    val warm=imageResource(Res.drawable.portal37_frost_warm)
    val on=imageResource(Res.drawable.portal37_frost_on)
    Canvas(modifier){
        val r=root.value?:return@Canvas
        val c=card.value?:return@Canvas
        registeredFull37(r.width,r.height,Offset(r.left-c.left,r.top-c.top)){
            // 210x467 frost uses exact normalized full registration; only the
            // clipped card pixels are visible. State blends with the base image.
            scale(FullArtWidth37/off.width,FullArtHeight37/off.height,pivot=Offset.Zero){fullBase37(portal,off,warm,on)}
        }
    }
}
