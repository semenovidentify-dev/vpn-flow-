package org.olcbox.app.vpn.service
fun main(){
    var accepted = 0
    for (epoch in 1L..3L) for (flags in 0..7) {
        val ok = SessionPolicy37.accept(epoch,2L,flags and 1 != 0,flags and 2 != 0,flags and 4 != 0)
        check(ok == (epoch==2L && flags==1))
        if (ok) accepted++
    }
    check(accepted==1)
    // Stop wins while the verified worker is parked immediately before commit.
    val lock = Any()
    val ready = java.util.concurrent.CountDownLatch(1)
    val resume = java.util.concurrent.CountDownLatch(1)
    var generation = 11L
    var status = "Connecting"
    var activated = 0
    var published = true
    val old = kotlin.concurrent.thread {
        val epoch = generation
        ready.countDown()
        resume.await()
        published = SessionPolicy37.commit(lock,epoch,{generation},{false}) {
            status = "Connected"
            activated++
        }
    }
    check(ready.await(3,java.util.concurrent.TimeUnit.SECONDS))
    synchronized(lock) {
        generation++
        status = "Stopping"
    }
    resume.countDown()
    old.join(3000)
    check(!old.isAlive && !published && activated==0 && status=="Stopping")
    check(!SessionPolicy37.commit(lock,generation,{generation},{true}){ activated++ })
    generation++
    check(SessionPolicy37.commit(lock,generation,{generation},{false}) {
        check(Thread.holdsLock(lock))
        status = "Connected"
        activated++
    })
    check(activated==1 && status=="Connected")
    println("RC37_STOP_AFTER_PROOF_BEFORE_PUBLICATION_PASS")
    val c = SessionClock37()
    check(c.elapsed(900)==null)
    c.update(false,true,910)
    check(c.elapsed(920)==null)
    c.update(true,false,1000)
    check(c.elapsed(999)==0L)
    c.update(true,false,2000)
    check(c.elapsed(2200)==1200L)
    c.update(false,true,2600)
    c.update(true,false,3500)
    check(c.elapsed(3700)==2700L)
    c.update(false,false,3800)
    check(c.elapsed(3900)==null)
    c.update(true,false,4000)
    check(c.elapsed(4100)==100L)
    println("RC37_CALLBACK_MATRIX_24_AND_MONOTONIC_SESSION_PASS")
}
