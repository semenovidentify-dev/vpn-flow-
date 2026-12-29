package org.olcbox.app.ui.features.home

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import kotlin.math.abs

/**
 * Keep the existing accessible, keyboard-activatable Compose clickable.
 * Cancel its touch click when a drag crosses slop, including a coalesced
 * final UP with the only meaningful position delta. Horizontal drags inside
 * the CTA own no settings motion; vertical movement remains available to
 * the parent ScrollView until release.
 */
internal fun Modifier.rejectPrimaryDrags371(enabled:Boolean):Modifier=pointerInput(enabled){
    if(!enabled)return@pointerInput
    awaitEachGesture {
        val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)
        var rejected=false
        var horizontal=false
        val slop=viewConfiguration.touchSlop
        do {
            val event=awaitPointerEvent(PointerEventPass.Initial)
            val change=event.changes.firstOrNull{it.id==down.id}?:break
            val dx=change.position.x-down.position.x
            val dy=change.position.y-down.position.y
            if(primaryDragReject371(dx,dy,slop,event.changes.size))rejected=true
            if(abs(dx)>=slop&&abs(dx)>abs(dy)||event.changes.size!=1)horizontal=true
            // Main-pass clickable receives cancellation rather than an UP-as-tap.
            // For a vertical drag do not consume its moves; scrolling may own them.
            if(rejected&&(horizontal||!change.pressed))event.changes.forEach{it.consume()}
        }while(event.changes.any{it.pressed})
    }
}
