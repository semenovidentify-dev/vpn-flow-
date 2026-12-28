package org.olcbox.app.ui.activities

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException

/** Artwork-only gesture target: no invisible global gesture competing with
 * a CTA/gear child or consuming a vertical scroll. All animation remains finite. */
internal class HomeSettingsSwipe369(
    val enabled:()->Boolean,
    val begin:()->Unit,
    val update:(Float)->Unit,
    val cue:()->Unit,
    val finish:(Boolean,Float,Boolean)->Unit
)
internal val LocalHomeSettingsSwipe369=compositionLocalOf<HomeSettingsSwipe369?>{null}

internal fun Modifier.artworkSettingsSwipe369(callbacks:()->HomeSettingsSwipe369?)=pointerInput(Unit){
    awaitEachGesture {
        val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Main)
        val cb=callbacks()?:return@awaitEachGesture
        val viewport=size.width.toFloat().coerceAtLeast(1f)
        if(!SettingsOpenGesture369.eligibleArtwork(cb.enabled(),down.position.x,viewport,24.dp.toPx()))
            return@awaitEachGesture
        var dragging=false
        var hapticSent=false
        var cancelled=false
        var dx=0f;var dy=0f;var velocityX=0f;var fraction=1f
        val slop=viewConfiguration.touchSlop
        val tracker=VelocityTracker()
        tracker.addPosition(down.uptimeMillis,down.position)
        try {
            while(true){
                // Children-first Main pass on the passive artwork. A vertical
                // scroll stays unconsumed and may be handled by the scroll parent.
                val event=awaitPointerEvent(PointerEventPass.Main)
                val change=event.changes.firstOrNull{it.id==down.id}
                if(change==null||event.changes.size!=1){cancelled=true;break}
                if(!change.pressed){
                    if(dragging){
                        change.consume()
                        tracker.addPosition(change.uptimeMillis,change.position)
                        velocityX=tracker.calculateVelocity().x
                    }
                    break
                }
                if(change.isConsumed){cancelled=true;break}
                tracker.addPosition(change.uptimeMillis,change.position)
                val delta=change.position-change.previousPosition
                dx+=delta.x;dy+=delta.y
                if(!dragging){
                    when(SettingsOpenGesture369.intention(dx,dy,slop)){
                        SettingsOpenGesture369.Intent.Reject->break
                        SettingsOpenGesture369.Intent.Wait->continue
                        SettingsOpenGesture369.Intent.Open->Unit
                    }
                    if(!cb.enabled())break
                    dragging=true;cb.begin()
                    fraction=(fraction+(dx+slop)/viewport).coerceIn(0f,1f)
                }else fraction=(fraction+delta.x/viewport).coerceIn(0f,1f)
                change.consume()
                val progress=1f-fraction
                cb.update(1f-progress*(0.78f+0.22f*progress))
                if(!hapticSent&&SettingsMotionPolicy.shouldCommit(progress,-dx/1.dp.toPx(),0f,false)){
                    hapticSent=true;cb.cue()
                }
            }
        }catch(e:CancellationException){cancelled=true;throw e}
        finally{
            if(dragging){
                val commit=SettingsMotionPolicy.shouldCommit(1f-fraction,-dx/1.dp.toPx(),-velocityX/1.dp.toPx(),cancelled)
                cb.finish(commit,if(cancelled)0f else velocityX/viewport,commit&&!hapticSent)
            }
        }
    }
}
