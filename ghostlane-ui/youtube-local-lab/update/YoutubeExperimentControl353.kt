package org.olcbox.app.vpn

import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.olcbox.app.vpn.service.OlcboxVpnActions

/** Explicit UI actions and an in-process snapshot. No service is launched by
 * observing state; no observer, scheduler, polling or WakeLock is created. */
internal object YoutubeExperimentControl353{
    const val ENABLE_ONLY="org.olcbox.app.internal.YOUTUBE_ENABLE_353"
    const val DISABLE="org.olcbox.app.internal.YOUTUBE_DISABLE_353"
    const val UPDATE="org.olcbox.app.internal.YOUTUBE_UPDATE_353"
    internal enum class Mode{Disabled,Starting,LocalWifi,StandardRtc,Held,Unavailable}
    internal data class State(val enabled:Boolean=false,val mode:Mode=Mode.Disabled,
        val update:ManualUpdatePhase353?=null,val lastApplied:Long?=null)
    private val current=MutableStateFlow(State())
    val state=current.asStateFlow()
    @Volatile var revokeActive:(()->Unit)?=null
    @Synchronized fun syncPreference(context:Context){
        val enabled=YoutubeExperimentPrefs353.enabled(context)
        val old=current.value
        if(old.enabled!=enabled)current.value=old.copy(enabled=enabled,mode=if(enabled)Mode.Held else Mode.Disabled)
    }
    @Synchronized fun mode(enabled:Boolean,mode:Mode){
        val old=current.value
        current.value=old.copy(enabled=enabled,mode=if(enabled)mode else Mode.Disabled)
    }
    @Synchronized fun update(phase:ManualUpdatePhase353,date:Long?){
        val old=current.value
        current.value=old.copy(update=phase,lastApplied=date?:old.lastApplied)
    }
    @Synchronized fun appliedDate(date:Long?){current.value=current.value.copy(lastApplied=date)}
    fun request(context:Context,action:String):Boolean {
        require(action==ENABLE_ONLY||action==DISABLE||action==UPDATE)
        if(action==DISABLE)revokeActive?.invoke()
        val app=context.applicationContext
        val intent=Intent().apply{setClassName(app.packageName,OlcboxVpnActions.SERVICE_CLASS_NAME);this.action=action}
        return try{
            if(action==ENABLE_ONLY)ContextCompat.startForegroundService(app,intent) else app.startService(intent)
            true
        }catch(_:RuntimeException){false}
    }
}
