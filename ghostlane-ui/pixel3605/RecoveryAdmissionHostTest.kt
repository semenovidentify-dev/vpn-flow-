package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

fun main() {
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    fun lazyJob() = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
    val gate = RtcAttemptGate()
    val slot = GenerationRecoverySlot(gate)
    val pool = Executors.newFixedThreadPool(2)
    try {
        val g = gate.advanceGeneration()
        val live = lazyJob()
        check(slot.install(g, null, live))
        val cancelled = lazyJob().also { it.cancel() }
        check(!slot.install(g, null, cancelled)) { "already cancelled job accepted" }
        check(live.isActive && slot.hasPending()) { "cancelled proposal evicted live recovery" }
        val complete = owner.launch { }
        check(complete.isCompleted)
        check(!slot.install(g, null, complete))
        check(live.isActive && slot.hasPending())
        // Duplicate admission of the live job must not cancel it.
        check(!slot.install(g, null, live))
        check(live.isActive && slot.hasPending())
        slot.cancelForGeneration(g)
        println("PASS cancelled/completed/duplicate proposals cannot evict current recovery")
        repeat(500) {
            val epoch = gate.advanceGeneration()
            val good = lazyJob()
            val dead = lazyJob().also { it.cancel() }
            val go = CountDownLatch(1)
            val x = pool.submit { go.await(); check(slot.install(epoch, null, good)) }
            val y = pool.submit { go.await(); check(!slot.install(epoch, null, dead)) }
            go.countDown()
            x.get(10, TimeUnit.SECONDS); y.get(10, TimeUnit.SECONDS)
            check(good.isActive && slot.hasPending())
            slot.cancelForGeneration(epoch)
            check(good.isCancelled && !slot.hasPending())
        }
        println("PASS 500 concurrent valid/cancelled recovery proposals")
        val epoch = gate.advanceGeneration()
        val previous = lazyJob(); val next = lazyJob()
        check(slot.install(epoch, null, previous)); check(slot.install(epoch, null, next))
        check(previous.isCancelled && next.isActive && slot.hasPending())
        check(slot.claim(epoch, null, next)); next.cancel()
        println("PASS valid replacement and claim unchanged")
    } finally { pool.shutdownNow(); owner.cancel() }
}
