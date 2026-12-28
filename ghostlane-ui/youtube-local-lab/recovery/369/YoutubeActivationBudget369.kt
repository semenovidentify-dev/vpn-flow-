package org.olcbox.app.vpn

import java.util.concurrent.atomic.AtomicBoolean

/** Bounded per committed enable cycle; never owns a timer, job or wake lock. */
internal class YoutubeActivationBudget369 {
    private val refreshed=AtomicBoolean(false)
    private val retried=AtomicBoolean(false)
    fun claimRefresh():Boolean=refreshed.compareAndSet(false,true)
    fun claimRetry():Boolean=retried.compareAndSet(false,true)
    fun reset(){refreshed.set(false);retried.set(false)}
    companion object {
        fun fresh(now:Long,last:Long?):Boolean=last!=null && last>=0 && now>=last && now-last<21600L
        fun <T> automaticCandidates(candidates:List<T>):List<T> = candidates.take(1)
    }
}
