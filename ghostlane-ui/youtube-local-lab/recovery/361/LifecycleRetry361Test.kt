package org.olcbox.app.vpn.service

import kotlin.test.*
import kotlinx.coroutines.*
import kotlinx.coroutines.test.*

@OptIn(ExperimentalCoroutinesApi::class)
class LifecycleRetry361Test {
    @Test fun staleCleanupCannotCancelColdRetry() = runTest {
        val owner=CleanupOwner361()
        var generation=1L
        owner.claim(generation,true,1)
        var retry:Job?=null
        var attempts=0
        var monitors=0
        var nativeStops=0
        val stop=CompletableDeferred<Unit>()
        val cleanup=launch {
            nativeStops++
            stop.await()
            if(owner.owns(generation)){retry?.cancel();retry=null}
        }
        generation++
        val requested=generation
        val intent=RetryStart361(false,true,true)
        val waiter=launch {
            val done=withTimeoutOrNull(12_000){cleanup.join();true} ?: false
            assertFalse(done)
            retry=launch(start=CoroutineStart.LAZY) {
                delay(4_000)
                if(retryOwns361(requested,generation,retry,coroutineContext[Job],isActive,true)){
                    retry=null
                    assertTrue(intent.fullRestart && intent.restart)
                    if(!intent.migration)monitors++
                    attempts++
                }
            }
            retry!!.start()
        }
        runCurrent();advanceTimeBy(13_000);runCurrent()
        stop.complete(Unit);runCurrent()
        assertTrue(retry?.isActive==true)
        advanceTimeBy(3_000);runCurrent();waiter.join()
        assertEquals(1,attempts);assertEquals(1,monitors);assertEquals(1,nativeStops)
    }

    @Test fun secondStopReusesCleanupAndInvalidatesWaitingStart()=runTest {
        val owner=CleanupOwner361()
        var generation=1L
        owner.claim(generation,true,1)
        val stop=CompletableDeferred<Unit>()
        var cleanups=0
        var stopped=0
        var attempts=0
        var wakeHeld=false
        var retry:Job?=null
        val cleanup=launch {
            cleanups++;stop.await()
            if(owner.owns(generation)){retry?.cancel();retry=null}
            if(owner.stops(generation)){assertEquals(3,owner.stopId(generation));stopped++}
        }
        generation++
        val requested=generation
        wakeHeld=true
        val waiting=launch {
            val done=withTimeoutOrNull(12_000){cleanup.join();true} ?: false
            if(!done){
                retry=launch(start=CoroutineStart.LAZY){
                    delay(4_000)
                    if(retryOwns361(requested,generation,retry,coroutineContext[Job],isActive,true)) attempts++
                }
                retry!!.start()
            }
        }
        runCurrent();advanceTimeBy(13_000);runCurrent()
        generation++;owner.claim(generation,true,3)
        waiting.cancel();retry?.cancel();retry=null;wakeHeld=false
        stop.complete(Unit);runCurrent();advanceTimeBy(5_000);runCurrent()
        assertEquals(1,cleanups);assertEquals(1,stopped);assertEquals(0,attempts);assertFalse(wakeHeld)
    }

    @Test fun replacedRetryAndStoppedBridgeCannotRunStaleAttempt()=runTest {
        for(wanted in listOf(true,false)){
            var generation=1L
            val requested=generation
            var retry:Job?=null
            var starts=0
            var actualMode:Boolean?=null
            val bridge=CompletableDeferred<Unit>()
            val wait=launch {
                assertFalse(withTimeoutOrNull(5_000){bridge.await();true}?:false)
                retry=launch(start=CoroutineStart.LAZY) {
                    delay(4_000)
                    if(retryOwns361(requested,generation,retry,coroutineContext[Job],isActive,true)){
                        retry=null;assertTrue(bridge.isCompleted);actualMode=wanted;starts++
                    }
                }
                retry!!.start()
            }
            runCurrent();advanceTimeBy(5_000);runCurrent()
            val old=retry!!
            assertFalse(retryOwns361(requested,generation,Any(),old,true,true))
            bridge.complete(Unit);advanceTimeBy(4_000);runCurrent();wait.join()
            assertEquals(1,starts)
            generation++
            assertFalse(retryOwns361(requested,generation,old,old,true,true))
            assertEquals(wanted,actualMode)
        }
    }

    @Test fun cleanupOwnerTracksLatestStopAndDestroyDoesNotStopService(){
        val owner=CleanupOwner361()
        owner.claim(1,true,1);assertTrue(owner.stops(1));assertEquals(1,owner.stopId(1))
        assertFalse(owner.owns(2));assertNull(owner.stopId(2))
        owner.claim(3,true,3);assertTrue(owner.stops(3));assertFalse(owner.owns(1))
        owner.claim(4,false);assertTrue(owner.owns(4));assertFalse(owner.stops(4));assertNull(owner.stopId(4))
        val job=Any()
        assertFalse(retryOwns361(4,4,job,job,false,true))
        assertFalse(retryOwns361(4,4,job,job,true,false))
        assertTrue(retryOwns361(4,4,job,job,true,true))
    }
}
