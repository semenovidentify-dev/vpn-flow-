package org.olcbox.app.ui.features.home

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext
import kotlin.coroutines.coroutineContext
import kotlin.math.hypot
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.roundToInt
import multiplatform_app.sharedui.generated.resources.Res
import org.jetbrains.compose.resources.ExperimentalResourceApi
import org.jetbrains.compose.resources.decodeToImageBitmap

internal data class OrbPulse111(val p:OrbPoint111,val age:Float=0f)
@Stable
internal class InteractiveOrbSession111 {
    var image by mutableStateOf<ImageBitmap?>(null)
    var ball by mutableStateOf(OrbPoint111(OrbRestX111,OrbRestY111))
    var dragging by mutableStateOf(false)
    var pulses by mutableStateOf(emptyList<OrbPulse111>())
    var generation by mutableIntStateOf(0)
    var lastDispatch=Long.MIN_VALUE
    fun pulse(p:OrbPoint111){pulses=(pulses+OrbPulse111(p)).takeLast(5)}
    fun release(){dragging=false;generation++}
}

@OptIn(ExperimentalResourceApi::class)
@Composable
internal fun rememberInteractiveOrb111(visible:Boolean,showOrb:Boolean):InteractiveOrbSession111 {
    val s=remember{InteractiveOrbSession111().apply{ball=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)}}
    LaunchedEffect(s){
        s.image=withContext(Dispatchers.Default){try{
            Res.readBytes("files/optical_ripple/interactive-orb.webp").decodeToImageBitmap()
                .takeIf{it.width==208&&it.height==208}
        }catch(e:CancellationException){throw e}catch(e:Exception){null}}
    }
    LaunchedEffect(s,visible,showOrb,s.dragging,s.generation){
        val target=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)
        if(!visible){s.ball=target;s.dragging=false;s.pulses=emptyList();return@LaunchedEffect}
        if(s.dragging&&showOrb)return@LaunchedEffect
        if(!showOrb)s.dragging=false
        val durationScale=coroutineContext[MotionDurationScale]?.scaleFactor?:1f
        val from=s.ball
        if(from==target)return@LaunchedEffect
        if(durationScale<=0f){s.ball=target;return@LaunchedEffect}
        val start=withFrameNanos{it}
        while(isActive){
            val t=((withFrameNanos{it}-start)/1_000_000f/(220f*durationScale.coerceIn(.25f,3f))).coerceIn(0f,1f)
            val a=1f-(1f-t)*(1f-t)*(1f-t)
            // Bounded damped return in X; vertically sink/restore monotonically.
            val ax=if(t>=1f)1f else 1f-exp(-7f*t)*cos(8f*t)
            s.ball=OrbPoint111((from.x+(target.x-from.x)*ax).coerceIn(102f,330f),from.y+(target.y-from.y)*a)
            if(t>=1f)break
        }
    }
    val pulsing=s.pulses.isNotEmpty()
    LaunchedEffect(s,visible,pulsing){
        if(!visible||(coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){s.pulses=emptyList();return@LaunchedEffect}
        if(!pulsing)return@LaunchedEffect
        var prev=withFrameNanos{it}
        while(isActive&&s.pulses.isNotEmpty()){
            val now=withFrameNanos{it};val dt=((now-prev)/1_000_000_000f).coerceIn(0f,.05f);prev=now
            s.pulses=s.pulses.map{it.copy(age=it.age+dt)}.filter{it.age<.95f}
        }
    }
    return s
}

@Composable
internal fun Modifier.interactiveOrbGestures111(session:InteractiveOrbSession111,action:OrbAction111,route:AdaptiveRoute369?,visible:Boolean,eligible:(Float,Float)->Boolean,dispatch:()->Unit):Modifier {
    val latestAction by rememberUpdatedState(action)
    val latestRoute by rememberUpdatedState(route)
    val latestDispatch by rememberUpdatedState(dispatch)
    val latestEligible by rememberUpdatedState(eligible)
    return this.pointerInput(session,visible){
        if(!visible)return@pointerInput
        awaitEachGesture{
            val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)
            if(down.isConsumed||session.image==null||!latestEligible(down.position.x,down.position.y))return@awaitEachGesture
            val a=latestAction
            val initialRoute=latestRoute
            val p=orbLogical111(down.position.x,down.position.y,size.width.toFloat(),size.height.toFloat())
            val touch=orbTouch111(p,a,session.ball)
            if(touch==OrbTouch111.Outside)return@awaitEachGesture
            val owns=touch==OrbTouch111.VisibleOrb||touch==OrbTouch111.HiddenZone
            if(owns)down.consume()
            val initialBall=session.ball
            var dx=0f;var dy=0f;var peak=0f;var elapsed=0L;var cancelled=false;var lastWave=down.uptimeMillis
            val logicalSlop=(viewConfiguration.touchSlop/maxOf(size.width/432f,size.height/970f)).coerceAtLeast(5f)
            if(touch==OrbTouch111.VisibleOrb)session.dragging=true
            if(touch==OrbTouch111.Water||touch==OrbTouch111.HiddenZone)session.pulse(p)
            try{
                while(true){
                    val ev=awaitPointerEvent(PointerEventPass.Initial)
                    val change=ev.changes.firstOrNull{it.id==down.id}
                    if(change==null||ev.changes.size!=1||change.isConsumed||latestAction!=a||!orbRouteStable111(a,initialRoute,latestRoute)){cancelled=true;break}
                    val pos=orbLogical111(change.position.x,change.position.y,size.width.toFloat(),size.height.toFloat())
                    dx=pos.x-p.x;dy=pos.y-p.y;peak=maxOf(peak,hypot(dx,dy));elapsed=(change.uptimeMillis-down.uptimeMillis).coerceAtLeast(0L)
                    if(owns)change.consume()
                    if(touch==OrbTouch111.VisibleOrb&&peak>logicalSlop){
                        val oldBall=session.ball;val nextBall=orbDrag111(initialBall,dx,dy)
                        session.ball=nextBall
                        if(oldBall.y+OrbRadius111<OrbSurface111&&nextBall.y+OrbRadius111>=OrbSurface111&&change.uptimeMillis-lastWave>=80L){
                            session.pulse(OrbPoint111(nextBall.x,OrbSurface111));lastWave=change.uptimeMillis
                        }
                    }
                    if(change.uptimeMillis-lastWave>=80L&&peak>logicalSlop&&pos.y in OrbSurface111..680f){
                        session.pulse(pos);lastWave=change.uptimeMillis
                    }
                    if(!change.pressed){
                        if(orbCommand111(a,touch,dx,dy,peak,elapsed,logicalSlop,cancelled)&&
                            (session.lastDispatch==Long.MIN_VALUE||change.uptimeMillis-session.lastDispatch>=450L)){
                            session.lastDispatch=change.uptimeMillis
                            if(a==OrbAction111.Start)session.pulse(OrbPoint111(session.ball.x,OrbSurface111))
                            latestDispatch()
                        }
                        break
                    }
                }
            }finally{if(touch==OrbTouch111.VisibleOrb)session.release()}
        }
    }
}

@Composable
internal fun InteractiveOrbArtwork111(session:InteractiveOrbSession111,visible:Boolean,refract:ImageBitmap?,modifier:Modifier=Modifier){
    Canvas(modifier){
        val factor=maxOf(size.width/432f,size.height/970f);if(factor<=0f)return@Canvas
        translate((size.width-432f*factor)/2f,(size.height-970f*factor)/2f){scale(factor,factor,pivot=Offset.Zero){
            val p=session.ball
            if(p.y-OrbRadius111<OrbSurface111)session.image?.let{image->
                // No floating or translucent ghost survives under the surface.
                clipRect(left=0f,top=0f,right=432f,bottom=OrbSurface111){
                    // Exact sprite has transparent 4.5-pixel crop margin. Preserve raytraced radius.
                    val half=OrbRadius111*(208f/198f)
                    drawImage(image,dstOffset=IntOffset((p.x-half).roundToInt(),(p.y-half).roundToInt()),
                        dstSize=IntSize((2*half).roundToInt(),(2*half).roundToInt()),filterQuality=FilterQuality.Medium)
                }
            }
            if(visible)for(w in session.pulses){
                val r=12f+175f*w.age;val ry=r*orbRippleAspect111(w.p.y);val fade=(1f-w.age/.95f).coerceIn(0f,1f)
                clipRect(left=0f,top=OrbSurface111,right=432f,bottom=735f){
                    // GPU-composited annular refraction of the *same* static
                    // optical texture. No bitmap reads / shader CPU simulation.
                    // During moving proof or pending do not replace the real
                    // artwork with static patches; just retain subtle highlights.
                    if(refract!=null){
                        val band=(5f+3f*w.age).coerceAtMost(ry*.8f)
                        val outer=Rect(w.p.x-r,w.p.y-ry,w.p.x+r,w.p.y+ry)
                        val inner=Rect(outer.left+band,outer.top+band*.58f,outer.right-band,outer.bottom-band*.58f)
                        val annulus=Path().apply{fillType=PathFillType.EvenOdd;addOval(outer);addOval(inner)}
                        clipPath(annulus){
                            drawImage(refract,dstOffset=IntOffset(((w.p.x-216f)/100f*fade).roundToInt(),(3f*fade).roundToInt()),
                                dstSize=IntSize(432,970),alpha=.78f*fade,filterQuality=FilterQuality.Medium)
                        }
                    }
                    drawOval(Color.White.copy(alpha=(if(refract==null).23f else .12f)*fade),topLeft=Offset(w.p.x-r,w.p.y-ry),size=Size(2*r,2*ry),style=Stroke(1.2f))
                    drawOval(Color(0xFF536467).copy(alpha=(if(refract==null).12f else .07f)*fade),topLeft=Offset(w.p.x-r+2,w.p.y-ry+1),size=Size(2*r-4,2*ry-2),style=Stroke(.75f))
                }
            }
        }}
    }
}
