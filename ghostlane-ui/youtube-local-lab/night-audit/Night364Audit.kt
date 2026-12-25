package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.olcbox.app.vpn.*

fun main()=runBlocking {
    var policyCases=0
    // Exhaustive combinations of policy inputs; direct Wi-Fi is permitted only
    // for the proven official owner on validated physical Wi-Fi, never LTE.
    for (kind in DpiPhysical.entries) for (handle in listOf(null,0L,7L)) for (mask in 0 until 1024) {
        fun bit(n:Int)=mask and (1 shl n)!=0
        val uid=if(bit(0))12345 else null
        val input=DpiInputs(true,DpiNetwork(kind,handle,bit(1)),uid,bit(2),bit(3),bit(4),
            bit(5),bit(6),bit(7),bit(8),bit(9))
        for (owner in listOf(null,-1,12345,54321)) {
            val route=YoutubeLocalPolicy.route(input,owner)
            if(route==DpiFlow.LocalWifi)check(kind==DpiPhysical.Wifi && handle==7L &&
                bit(1) && uid==12345 && owner==12345 && !bit(2) && !bit(3) && !bit(4) && bit(8) && !bit(9))
            if(bit(2))check(route==DpiFlow.Hold)
            if(owner==null || owner<0)check(route!=DpiFlow.LocalWifi && route!=DpiFlow.Baseline)
            policyCases++
        }
    }
    var revokes=0
    val transitions=YoutubeTransition353{revokes++}
    val wifi1=DpiNetwork(DpiPhysical.Wifi,11L,true)
    val wifi2=DpiNetwork(DpiPhysical.Wifi,22L,true)
    repeat(1000){
        val old=transitions.begin(wifi1,12345,true,true,false,false,false,true)
        check(transitions.ready(old,false,true,true))
        check(transitions.select(old.generation,12345,6,443,true)==DpiFlow.LocalWifi)
        check(transitions.select(old.generation,null,6,443,true)==DpiFlow.Rtc)
        val current=transitions.begin(wifi2,12345,true,true,false,false,false,true)
        check(!transitions.ready(old,false,true,true))
        check(transitions.select(old.generation,12345,6,443,true)==DpiFlow.Hold)
        transitions.lost(wifi1.handle) // late callback for first physical network
        check(transitions.ready(current,false,true,true))
        check(transitions.select(current.generation,12345,17,443,true)==DpiFlow.LocalWifi)
        check(transitions.select(current.generation,54321,6,443,true)==DpiFlow.Baseline)
        transitions.lost(wifi2.handle)
        check(transitions.select(current.generation,12345,6,443,true)==DpiFlow.Hold)
        check(!transitions.ready(current,false,true,true))
    }
    check(revokes==3000)
    println("NIGHT364_POLICY_MATRIX PASS cases=$policyCases handovers=1000 revokes=$revokes")

    val fence=NetworkLossFence359<String,Any>()
    val cleanup=CleanupOwner361()
    repeat(1000) { i ->
        val g=3L*i+1
        fence.advance(g)
        val old=NetworkLossFence359.Loss("wifi-a",g)
        val oldJob=Any();check(fence.install(old,oldJob).accepted)
        fence.noteAvailable(g,old,"wifi-a");check(fence.canSelectReturned(g,old,"wifi-a"))
        check(fence.advance(g+1)===oldJob)
        val fresh=NetworkLossFence359.Loss("wifi-b",g+1)
        val freshJob=Any();check(fence.install(fresh,freshJob).accepted)
        check(!fence.resolve(g,old).accepted && fence.owns(fresh))
        check(fence.resolve(g+1,fresh).previous===freshJob)
        cleanup.claim(g,true,i)
        check(!cleanup.owns(g+1))
        cleanup.claim(g+2,true,i+1)
        check(cleanup.stopId(g+2)==i+1 && !cleanup.stops(g))
        val retry=Any()
        check(!retryOwns361(g,g+2,retry,retry,true,true))
        check(retryOwns361(g+2,g+2,retry,retry,true,true))
    }
    println("NIGHT364_LIFECYCLE_FENCES PASS sequences=1000")

    // Real coroutine join path, not a pure simulation of join: stalled manual
    // update persists, exit suspends outside mutex, then latest owner rechecks.
    repeat(120) { i ->
        val lock=Mutex()
        val persist=CompletableDeferred<Unit>()
        var ticket=1L
        var generation=1L
        var recovery=0
        val update=launch { persist.await() }
        val checked=CompletableDeferred<Unit>()
        val exit=launch {
            awaitYoutubeBridgeUpdate364 {
                lock.withLock {
                    checked.complete(Unit)
                    if(!localYoutubeBridgeRecovery363(generation==1L,true,ticket==1L,false,false,true))null
                    else if(!update.isCompleted)update
                    else {recovery++;null}
                }
            }
        }
        checked.await()
        check(recovery==0)
        // Would deadlock if actual helper were to retain the caller lock while joining.
        withTimeout(1_000){lock.withLock{
            if(i%3==1)ticket=2L
            if(i%3==2)generation=2L
        }}
        persist.complete(Unit)
        withTimeout(1_000){exit.join()}
        check(recovery==if(i%3==0)1 else 0)
    }
    val burst=RtcRemoteStreamBurst363()
    repeat(100){i->
        val s="2026/12/25 19:21:05 sid=$i connect failed: sid=$i: remote not ready (read_err=io: read/write on closed pipe)"
        check(RtcRecoverySignal.classify(s)==RtcRecoverySignal.RemoteStreamClosed)
        check(burst.accept(7L,1000L)==(i==0))
    }
    check(burst.accept(7L,2000L));check(burst.accept(7L,3000L))
    check(RtcRecoverySignal.classify("ICE connection state changed: failed")==RtcRecoverySignal.Failed)
    check(RtcRecoverySignal.classify("control read/write on closed pipe")==RtcRecoverySignal.IoFailure)
    check(!manualYoutubeUpdateOwned364(1,2,true,true,true))
    check(!manualYoutubeUpdateOwned364(1,1,true,true,true,true))
    check(manualYoutubeUpdateOwned364(1,1,true,true,true))
    for(api in 24..37) {
        check(YoutubePlatformSupport364.externalStore(api)==(api>=26))
        check(YoutubePlatformSupport364.wifiIdentity(api)==(api>=29))
    }
    println("NIGHT364_COROUTINE_UPDATE_RTC_AND_API PASS interleavings=120 old_streams=100")
}
