package org.olcbox.app.vpn.service

import kotlinx.coroutines.*

fun main()=runBlocking {
    val owner=CleanupOwner361()
    var generation=1L
    owner.claim(generation,true,1)
    val oldStop=CompletableDeferred<Unit>()
    val retryDeadline=CompletableDeferred<Unit>()
    var job:Job?=null
    var started=0
    var monitors=0
    var stops=0
    var resets=0
    val cleanup=launch { stops++;oldStop.await();if(owner.owns(generation)){resets++;job?.cancel();job=null} }
    generation++
    val requested=generation
    val cold=RetryStart361(false,true,true)
    job=launch(start=CoroutineStart.LAZY){
        retryDeadline.await()
        if(retryOwns361(requested,generation,job,coroutineContext[Job],isActive,true)){
            job=null
            check(cold.fullRestart && cold.restart)
            if(!cold.migration)monitors++
            started++
        }
    }
    job!!.start()
    yield()
    oldStop.complete(Unit);cleanup.join()
    check(resets==0 && job?.isActive==true)
    retryDeadline.complete(Unit);yield()
    check(started==1 && monitors==1 && stops==1)
    val secondStop=CompletableDeferred<Unit>()
    val deadline2=CompletableDeferred<Unit>()
    generation++;owner.claim(generation,true,3)
    val cleanup2=launch {stops++;secondStop.await();if(owner.owns(generation)) {resets++;job?.cancel();job=null};check(owner.stopId(generation)==5)}
    generation++;val target=generation
    job=launch(start=CoroutineStart.LAZY){deadline2.await();if(retryOwns361(target,generation,job,coroutineContext[Job],isActive,true))started++}
    job!!.start();yield()
    generation++;owner.claim(generation,true,5)
    job?.cancel();job=null
    secondStop.complete(Unit);cleanup2.join()
    deadline2.complete(Unit);yield()
    check(started==1 && stops==2 && resets==1)
    for(mode in listOf(true,false)){
        val pending=Any();val replacement=Any()
        check(!retryOwns361(generation,generation,replacement,pending,true,true))
        check(retryOwns361(generation,generation,pending,pending,true,true))
        check(!retryOwns361(generation-1,generation,pending,pending,true,true))
        check(!retryOwns361(generation,generation,pending,pending,false,true))
        check(!retryOwns361(generation,generation,pending,pending,true,false))
        val retry=RetryStart361(true,true,true);check(retry.migration && retry.fullRestart && retry.restart)
        println("Bridge retry guard mode=$mode PASS")
    }
    owner.claim(++generation,false)
    check(owner.owns(generation) && !owner.stops(generation) && owner.stopId(generation)==null)
    println("OBHODUS_361_LIFECYCLE_HOST PASS")
}
