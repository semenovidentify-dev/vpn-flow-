package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import org.olcbox.app.ui.features.home.*
import org.olcbox.app.vpn.NativeTunnelRun
import java.util.concurrent.CountDownLatch

private var assertions=0
private fun check372(value:Boolean,label:String){check(value){label};assertions++;println("PASS $label")}

private fun ready(flags:List<Boolean>):Boolean=CleanupDrain372.ready(flags[0],flags[1],flags[2],flags[3],flags[4],flags[5],flags[6],flags[7],flags[8],flags[9])
fun main()=runBlocking {
    val ok=listOf(true,false,false,false,false,false,false,false,false,false)
    check372(ready(ok),"all visible resources drained + old startup ended")
    for (i in ok.indices) {
        val residual=ok.toMutableList();residual[i]=!residual[i]
        check372(!ready(residual),"residual / startup incomplete $i blocks Disconnected")
    }
    val process=ProcessCleanupGate372<CompletableDeferred<Unit>>()
    val old=Any();val replacement=Any();val barrier=CompletableDeferred<Unit>();val newer=CompletableDeferred<Unit>()
    check372(process.claim(old,barrier),"old owner claims process cleanup before stop")
    check372(process.pending()===barrier,"start awaits exact session cleanup barrier")
    check372(!process.claim(replacement,newer),"other Service instance cannot replace live process cleanup")
    check372(!process.finish(replacement,barrier){error("foreign finish")},"foreign onDestroy cannot release old barrier")
    var phase=ObhodusPhase.Stopping
    fun choice()=adaptiveChoice369(ObhodusPhase.Disconnected,ObhodusPhase.Disconnected,phase,AdaptiveRoute369.Wifi,true,true)
    val held=adaptiveChoice369(ObhodusPhase.Disconnected,ObhodusPhase.Reconnecting,ObhodusPhase.Reconnecting,AdaptiveRoute369.Wifi,true,true)
    check372(held.action==AdaptiveAction369.Cancel&&held.route==AdaptiveRoute369.Lte,"LTE loss plus selected Wi-Fi still cancels old LTE owner")
    check372(choice().action==AdaptiveAction369.Wait,"Stop requested: Wi-Fi CTA disabled while cleanup pending")
    check372(adaptiveDisplayPhase369(choice(),phase,ObhodusPhase.Disconnected,ObhodusPhase.Disconnected)==ObhodusPhase.Stopping,"portal observes Stopping not Started")
    val waiting=async{withTimeoutOrNull(20){barrier.await();true}?:false}
    check372(!waiting.await(),"bounded startup wait timeout is not completion")
    check372(process.pending()===barrier&&choice().action==AdaptiveAction369.Wait,"timeout does not release admission or enable CTA")
    val dropped=launch{barrier.await()}; delay(10);dropped.cancelAndJoin()
    check372(process.pending()===barrier&&!barrier.isCompleted,"cancelled waiter cannot cancel process cleanup")
    val native=NativeTunnelRun();val entered=CountDownLatch(1);val release=CountDownLatch(1)
    val thread=Thread{entered.countDown();release.await()};thread.start();entered.await();native.started(thread)
    native.waited(thread,false)
    check372(!native.mayStart(),"timed-out HEV remains owned, new HEV denied")
    check372(!ready(ok.toMutableList().apply { this[3]=!native.mayStart() }),"HEV still alive delays publication")
    release.countDown();thread.join();native.waited(thread,true)
    check372(native.mayStart(),"actual HEV termination releases native run")
    val ownership=CleanupOwner361();ownership.claim(1,true,23)
    check372(ownership.stops(1)&&ownership.stopId(1)==23,"matching STOP startId authorized")
    ownership.claim(2,false)
    check372(!ownership.owns(1)&&!ownership.stops(2),"onDestroy reclaim invalidates stale stopSelfResult")
    check372(ownership.owns(2),"same cleanup can still finish newer stop generation")
    var accepted=0
    val future=async {barrier.await(); if(choice().action==AdaptiveAction369.Start) { accepted++; phase=ObhodusPhase.Connecting }}
    check372(process.finish(old,barrier){
        check(process.pending()==null)
        phase=ObhodusPhase.Disconnected
        barrier.complete(Unit)
    },"publish Disconnected only after exact gate release and drain")
    future.await()
    check372(accepted==1&&phase==ObhodusPhase.Connecting,"one AWG start accepted after drain, not before")
    check372(choice().action!=AdaptiveAction369.Start,"second tap cannot start another owner")
    check372(!process.finish(old,barrier){error("duplicate publication")},"old cleanup cannot publish twice")
    check372(process.claim(replacement,newer),"new generation can claim next process cleanup")
    check372(!process.finish(old,barrier){error("stale completion")},"old service cannot clear or publish across new barrier")
    check372(process.pending()===newer,"new gate remains active")
    println("PASS $assertions cleanup assertions")
}
