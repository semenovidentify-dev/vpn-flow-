package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

fun main() {
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    fun job() = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
    try {
        val legacy = RecoveryJobSlot()
        val oldJob = job(); val newJob = job()
        legacy.install(newJob); legacy.install(oldJob)
        check(newJob.isCancelled && oldJob.isActive)
        legacy.cancelCurrent()
        println("REPRO 3603 stale install displaces new job")
        val gate = RtcAttemptGate(); val slot = GenerationRecoverySlot(gate)
        val a = gate.advanceGeneration(); val aa = checkNotNull(gate.beginAttempt(a, 1000))
        val b = gate.advanceGeneration(); val bb = checkNotNull(gate.beginAttempt(b, 2000))
        val fresh = job(); val stale = job()
        check(slot.install(b, bb, fresh)); check(!slot.install(a, aa, stale))
        slot.cancelForGeneration(a)
        check(stale.isCancelled && fresh.isActive && slot.hasPending())
        val cc = checkNotNull(gate.beginAttempt(b, 3000))
        val sameGenStale = job(); val current = job()
        check(slot.install(b, cc, current)); check(!slot.install(b, bb, sameGenStale))
        check(!slot.claim(b, bb, fresh) && sameGenStale.isCancelled && fresh.isCancelled && current.isActive)
        check(slot.hasPending()); check(slot.claim(b, cc, current)); current.cancel()
        println("PASS stale generation and same-generation attempt cannot install/claim; stale cancel rejected")
        val retired = job(); check(slot.install(b, cc, retired))
        gate.advanceGeneration(); check(!slot.hasPending()); slot.retireObsolete(); check(retired.isCancelled)
        println("PASS retirement on generation transition")
        val pool = Executors.newFixedThreadPool(2)
        try {
            repeat(500) {
                val g1 = gate.advanceGeneration(); val t1 = checkNotNull(gate.beginAttempt(g1, 1000))
                val g2 = gate.advanceGeneration(); val t2 = checkNotNull(gate.beginAttempt(g2, 2000))
                val j1 = job(); val j2 = job(); val go = CountDownLatch(1)
                val x = pool.submit { go.await(); check(!slot.install(g1, t1, j1)); slot.cancelForGeneration(g1) }
                val y = pool.submit { go.await(); check(slot.install(g2, t2, j2)); slot.retireObsolete() }
                go.countDown(); x.get(10, TimeUnit.SECONDS); y.get(10, TimeUnit.SECONDS)
                check(j1.isCancelled && j2.isActive && slot.hasPending())
                slot.cancelForGeneration(g2); check(j2.isCancelled && !slot.hasPending())
            }
        } finally { pool.shutdownNow() }
        println("PASS 500 concurrent stale/current installs and cancellation trials")
    } finally { owner.cancel() }
}
