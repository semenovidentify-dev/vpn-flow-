package org.olcbox.app.ui.features.home

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.layout.ContentScale
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.delay
import kotlin.coroutines.coroutineContext
import multiplatform_app.sharedui.generated.resources.*
import org.jetbrains.compose.resources.painterResource

/** Session lives above the Android Home subtree: opening settings destroys
 * Home but cannot repeat or advance a pending vignette behind the sheet. */
internal class PortalSession371 {
    var observation by mutableStateOf(PortalObservation371())
        private set
    fun record(next:PortalObservation371){ if(observation!=next)observation=next }
    fun hide() {
        val current=observation
        val phase=current.phase?:return
        if(portalPending371(phase,current.blocked))record(current.copy(beat=2))
    }
}
internal val LocalPortalSession371=compositionLocalOf<PortalSession371?>{null}

/** Finite visual-only vignette. Each frame has its own effect, launched only
 * after Compose observes that target, so CPU load cannot coalesce two timer
 * writes and silently skip a still. Reopening while pending holds. */
@Composable
internal fun rememberPortalFrame371(phase:ObhodusPhase,blocked:Boolean):PortalFrame371 {
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    val lifecycleState by lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    val fallback=remember{PortalSession371()}
    val session=LocalPortalSession371.current?:fallback
    val current=portalObservation371(session.observation,phase,blocked,visible)
    val pending=portalPending371(phase,blocked)
    LaunchedEffect(session,current,visible){
        session.record(current)
        if(!pending||!visible||current.beat>=2)return@LaunchedEffect
        if((coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){
            session.record(current.copy(beat=2));return@LaunchedEffect
        }
        // Wait for this frame's own composition/frame clock before starting
        // its dwell. No looping task, and a phase/visibility change cancels it.
        withFrameNanos { }
        delay(if(current.beat<0)140L else PortalBeatMillis371)
        if(session.observation==current)session.record(current.copy(beat=current.beat+1))
    }
    return portalFrame371(phase,blocked,current.beat)
}

@Composable
internal fun PortalArtwork371(frame:PortalFrame371,phase:ObhodusPhase,blocked:Boolean,modifier:Modifier=Modifier) {
    val lifecycleState by LocalLifecycleOwner.current.lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    // Keep an Off target for the first 140ms of a real pending phase so
    // the initial frame dissolves too. A stale ON is never drawn after loss
    // of proof, even as the Crossfade's former target.
    if(!visible||(!portalPending371(phase,blocked)&&frame==PortalFrame371.Off)){
        PortalImage371(frame,modifier)
    }else{
        Crossfade(targetState=frame,modifier=modifier,animationSpec=tween(220),label="Portal371") {
            PortalImage371(if(it==PortalFrame371.On&&frame!=PortalFrame371.On)frame else it,Modifier.fillMaxSize())
        }
    }
}

@Composable
private fun PortalImage371(frame:PortalFrame371,modifier:Modifier){
    val res=when(frame){
        PortalFrame371.Off->Res.drawable.obhodus_portal_off_371
        PortalFrame371.First->Res.drawable.obhodus_portal_first_371
        PortalFrame371.Second->Res.drawable.obhodus_portal_second_371
        PortalFrame371.Hold->Res.drawable.obhodus_portal_hold_371
        PortalFrame371.On->Res.drawable.obhodus_portal_on_371
    }
    Image(painterResource(res),contentDescription=null,modifier=modifier,contentScale=ContentScale.Fit)
}

/** Preblurred 360×36 strip of the actual bottom artwork overlap. Rendering the
 * small resource avoids realtime blur, another full-frame decode or timer. */
@Composable
internal fun PortalGlass371(frame:PortalFrame371,modifier:Modifier=Modifier){
    val res=when(frame){
        PortalFrame371.Off->Res.drawable.obhodus_glass_off_371
        PortalFrame371.First->Res.drawable.obhodus_glass_first_371
        PortalFrame371.Second->Res.drawable.obhodus_glass_second_371
        PortalFrame371.Hold->Res.drawable.obhodus_glass_hold_371
        PortalFrame371.On->Res.drawable.obhodus_glass_on_371
    }
    Image(painterResource(res),contentDescription=null,modifier=modifier,contentScale=ContentScale.FillBounds,alpha=.90f)
}
