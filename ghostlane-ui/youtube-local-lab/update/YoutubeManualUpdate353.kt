package org.olcbox.app.vpn

import android.content.Context
import android.net.Network
import android.os.SystemClock
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext

/** Driver proof is real, bound official-YouTube media traffic observed through
 * the local engine, not HTTP syntax success and not a claim about ads/rendering.
 * A driver must not fabricate observation when no official app traffic occurs. */
internal enum class ManualUpdatePhase353 { Fetching, Testing, Applied, NoCompatible, FailedRetained, CancelledRetained }
internal data class ManualTrialObservation353(val result:TypedDpiProbeResult,val elapsedMs:Long)
internal class YoutubeManualUpdate353(private val context:Context) {
    private fun store()=YoutubeTypedStore.open(YoutubeExternalAtomicFile(File(context.filesDir,"youtube-strategies-v2.bin").toPath()))
    fun lastWorkingCandidate(network:Network):TypedWorkingCandidate? {
        val key=YoutubeWifiProfileKey353.key(context,network,false) ?: return null
        val s=store()
        val token=s.begin(1,key)
        return s.lastWorking(token,1)
    }
    fun lastWorking(network:Network):TypedDpiProgram =
        lastWorkingCandidate(network)?.program ?: TypedDpiProgram.builtIn()
    fun confirmedFailure(network:Network,program:TypedDpiProgram):Boolean {
        val key=YoutubeWifiProfileKey353.key(context,network,false)?:return false
        val s=store();val token=s.begin(1,key)
        val current=s.lastWorking(token,1)?:return false
        if(current.program!=program)return false
        return s.rollback(token,1,current)==ExternalStoreResult.Saved
    }
    /** Explicit gesture only; caller owns a single cancellable job. Each trial
     * is bounded by the coordinator, and driver joins the old native session.
     * A failed fetch/probe never silently commits a different strategy.
     */
    suspend fun update(network:Network,operation:Long,stillCurrent:()->Boolean,
        prior:TypedDpiProgram,phase:(ManualUpdatePhase353,Long?)->Unit,
        trial:suspend (TypedDpiProgram,Long)->ManualTrialObservation353,
        restore:suspend (TypedDpiProgram)->Boolean) {
        var chosen=prior
        var attempted=false
        var completed=false
        var store:YoutubeTypedStore?=null
        try {
            if(!stillCurrent())return
            phase(ManualUpdatePhase353.Fetching,null)
            val imported=withContext(Dispatchers.IO){
                val key=YoutubeWifiProfileKey353.key(context,network,true)?:return@withContext null
                val s=store()
                if(s.isBlocked())return@withContext null
                val source=YoutubeTypedStrategySource.fetch(
                    YoutubeExternalGitHubRest(AndroidExternalGitHubReader(stillCurrent)),s.snapshot().highWater)?:return@withContext null
                if(!stillCurrent())return@withContext null
                val stored=s.observe(source,System.currentTimeMillis()/1000)
                if(stored!=ExternalStoreResult.Saved && stored!=ExternalStoreResult.NoChange)return@withContext null
                Triple(s,key,source)
            } ?: run {phase(ManualUpdatePhase353.FailedRetained,null);return}
            val (s,key,source)=imported
            store=s
            if(!stillCurrent())return
            if(source.candidates.isEmpty()){phase(ManualUpdatePhase353.NoCompatible,null);return}
            val token=s.begin(operation,key)
            val plan=s.startProbe(token,operation,source,SystemClock.elapsedRealtime())
                ?:run{phase(ManualUpdatePhase353.FailedRetained,null);return}
            phase(ManualUpdatePhase353.Testing,null)
            while(stillCurrent()){
                val next=plan.next(operation,SystemClock.elapsedRealtime())?:break
                attempted=true
                val observation=trial(next.candidate.program,next.maxDurationMs)
                if(!stillCurrent()){plan.revoke();break}
                if(!plan.complete(next,operation,SystemClock.elapsedRealtime(),observation.result,observation.elapsedMs))break
            }
            if(!stillCurrent()){phase(ManualUpdatePhase353.CancelledRetained,null);return}
            val winner=plan.winner(operation)
            if(winner==null){phase(ManualUpdatePhase353.FailedRetained,null);return}
            // Activate the chosen working transport only while this network is
            // still valid. Store selection after successful reconfiguration.
            if(!restore(winner.candidate.program) || !stillCurrent()){
                phase(ManualUpdatePhase353.FailedRetained,null);return
            }
            val now=System.currentTimeMillis()/1000
            val result=withContext(Dispatchers.IO){
                if(!stillCurrent())ExternalStoreResult.Rejected else s.promote(token,operation,plan,now)
            }
            if(result!=ExternalStoreResult.Saved && result!=ExternalStoreResult.NoChange){
                phase(ManualUpdatePhase353.FailedRetained,null);return
            }
            chosen=winner.candidate.program;completed=true
            phase(ManualUpdatePhase353.Applied,now*1000)
        }catch(e:CancellationException){
            phase(ManualUpdatePhase353.CancelledRetained,null);throw e
        }catch(_:Exception){phase(ManualUpdatePhase353.FailedRetained,null)}
        finally{
            store?.revoke()
            if(attempted && !completed && stillCurrent())
                withContext(NonCancellable){restore(chosen)}
        }
    }
}
