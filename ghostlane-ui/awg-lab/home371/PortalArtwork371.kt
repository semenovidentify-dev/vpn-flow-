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

/** Finite visual-only vignette; each effect instance performs at most 3 delays.
 * Reopening the foreground during a pending connection shows Hold, not a fake
 * restart. Stop, failure and cancellation synchronously map to Off. */
@Composable
internal fun rememberPortalFrame371(phase:ObhodusPhase,blocked:Boolean):PortalFrame371 {
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    val lifecycleState by lifecycle.currentStateFlow.collectAsState()
    val visible=LocalFlowHomeVisible.current&&lifecycleState.isAtLeast(Lifecycle.State.RESUMED)
    val pending=portalPending371(phase,blocked)
    // If composition is recreated while already pending (settings/back or
    // process foreground), begin at Hold. Only an observed new pending phase
    // while this home is present triggers the three-step vignette.
    var lastPhase by remember { mutableStateOf(phase) }
    var beat by remember(pending,phase) { mutableIntStateOf(if(pending&&lastPhase==phase)2 else -1) }
    SideEffect { lastPhase=phase }
    LaunchedEffect(pending,phase,visible){
        if(!pending)return@LaunchedEffect
        if(!visible || (coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){
            beat=2;return@LaunchedEffect
        }
        if(beat<0){delay(140L);beat=0}
        if(beat<1){delay(PortalBeatMillis371);beat=1}
        if(beat<2){delay(PortalBeatMillis371);beat=2}
    }
    return portalFrame371(phase,blocked,if(visible)beat else 2)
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
