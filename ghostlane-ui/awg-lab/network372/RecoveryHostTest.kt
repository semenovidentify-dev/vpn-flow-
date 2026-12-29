package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.UpstreamTransport
import org.olcbox.app.vpn.UpstreamCandidate
import org.olcbox.app.vpn.UpstreamNetworkSelector
import org.olcbox.app.vpn.TunnelSession
import kotlinx.coroutines.*
import java.util.concurrent.atomic.AtomicBoolean

private var tests=0
private fun verify(value:Boolean, label:String){check(value){label};tests++;println("PASS $label")}

fun main()=runBlocking {
    val p=ExplicitLteRecovery372
    val C=UpstreamTransport.Cellular; val W=UpstreamTransport.Wifi; val O=UpstreamTransport.Other
    val A=ExplicitLteRecovery372.Action.Proceed; val H=ExplicitLteRecovery372.Action.Wait; val E=ExplicitLteRecovery372.Action.RejectFirstStart
    for(t in listOf(C,W,O,null)) {
        verify(p.decide(false,t,true,true)==A,"Auto and AWG remain independent: $t")
        verify(p.decide(true,t,true,true)==if(t==C)A else H,"Established LTE recovery: $t")
        verify(p.decide(true,t,false,true)==if(t==C)A else E,"No verified TUN: $t")
        verify(p.decide(true,t,true,false)==if(t==C)A else E,"First connect not converted to endless hold: $t")
    }
    verify(UpstreamNetworkSelector.selectIndex(listOf(UpstreamCandidate(true,true,W),UpstreamCandidate(false,true,C)))==0,"Selected physical Wi-Fi precedence unchanged")
    verify(!p.mayUse(true,W)&&p.mayUse(true,C),"No silent Wi-Fi substitution for explicit LTE")
    verify(TunnelSession.holdsInterface(true,true,false),"Existing verified TUN remains held")
    verify(!TunnelSession.holdsInterface(true,false,false),"Failed first unverified TUN not held")
    val lossFence=NetworkLossFence359<String,Job>()
    lossFence.advance(1)
    val loss=NetworkLossFence359.Loss("LTE-A",1L)
    val pending=launch(start=CoroutineStart.LAZY){delay(120)}
    verify(lossFence.install(loss,pending).accepted,"loss owner installed")
    pending.start()
    delay(10)
    val waiting=async{recoveryReady332(0,{lossFence.job(1)},{true},250,true)}
    delay(20)
    verify(!waiting.isCompleted,"immediate explicit RTC failure waits pending selected loss")
    verify(lossFence.owns(loss),"waiter does not consume loss fence")
    verify(waiting.await(),"recovery allowed after bounded physical loss completion")
    val healthy=launch{delay(150)}
    verify(recoveryReady332(0,{healthy},{true},250,false)&&healthy.isActive,"normal immediate RTC/bridge fault does not wait")
    healthy.cancelAndJoin()
    verify(recoveryReady332(0,{null},{true},250,true),"explicit RTC fail without physical loss remains immediate")
    val independent=launch{delay(1_000)}
    val timed=async{recoveryReady332(0,{independent},{true},40,true)}
    verify(withTimeout(300){timed.await()}&&independent.isActive,"bounded wait leaves pending owner intact")
    independent.cancelAndJoin()
    val newer=launch{delay(120)}
    val current=AtomicBoolean(true)
    val stopped=async{recoveryReady332(0,{newer},{current.get()},250,true)}
    delay(10);current.set(false);newer.cancelAndJoin()
    verify(!stopped.await(),"STOP during grace prevents recovery")
    val activeJob=Any();val staleJob=Any()
    verify(!retryOwns361(1,2,activeJob,activeJob,true,true),"old generation cannot restart")
    verify(!retryOwns361(2,2,activeJob,staleJob,true,true),"old timer cannot restart after replacement")
    verify(!retryOwns361(2,2,activeJob,activeJob,true,false),"stopped status cannot restart")
    verify(retryOwns361(2,2,activeJob,activeJob,true,true),"current owner alone may restart")
    val currentLoss=NetworkLossFence359.Loss("LTE-A",2L)
    lossFence.advance(2)
    val j=Job();verify(lossFence.install(currentLoss,j).accepted,"new loss owner installed")
    verify(!lossFence.resolve(1,loss).accepted,"stale loss cannot resolve newer token")
    verify(!lossFence.canSelectReturned(2,currentLoss,"LTE-A"),"same handle not reselected prematurely")
    lossFence.noteAvailable(2,currentLoss,"LTE-A")
    verify(lossFence.canSelectReturned(2,currentLoss,"LTE-A"),"same handle true return recognized")
    verify(!lossFence.canSelectReturned(2,currentLoss,"Wi-Fi"),"Wi-Fi doesn't masquerade as returned LTE")
    j.cancel()
    println("PASS $tests host assertions")
}
