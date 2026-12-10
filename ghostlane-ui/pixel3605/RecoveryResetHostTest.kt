package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

fun main() {
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    fun job() = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
    val pool = Executors.newFixedThreadPool(2)
    try {
        val gate = RtcAttemptGate()
        val slot = GenerationRecoverySlot(gate)
        var attempts = 0
        val a = gate.advanceGeneration()
        val b = gate.advanceGeneration()
        val current = job()
        check(slot.install(b, null, current))
        attempts = 3
        check(!slot.resetForGeneration(a) { attempts = 0 })
        check(attempts == 3 && current.isActive && slot.hasPending())
        check(slot.resetForGeneration(b) { attempts = 0 })
        check(attempts == 0 && current.isCancelled && !slot.hasPending())
        println("PASS stale cleanup cannot reset current retry counters or cancel current job")
        repeat(500) {
            val stale = gate.advanceGeneration()
            val active = gate.advanceGeneration()
            val next = job()
            attempts = 5
            val go = CountDownLatch(1)
            val x = pool.submit { go.await(); check(!slot.resetForGeneration(stale) { attempts = 0 }) }
            val y = pool.submit { go.await(); check(slot.install(active, null, next)) }
            go.countDown()
            x.get(10, TimeUnit.SECONDS); y.get(10, TimeUnit.SECONDS)
            check(attempts == 5 && next.isActive && slot.hasPending())
            check(slot.resetForGeneration(active) { attempts = 0 })
            check(attempts == 0 && next.isCancelled && !slot.hasPending())
        }
        println("PASS 500 concurrent cleanup/install scenarios")
        val c = gate.advanceGeneration()
        val j = job()
        check(slot.install(c, null, j))
        var successor: Job? = null
        j.invokeOnCompletion {
            val d = gate.advanceGeneration()
            successor = job()
            check(slot.install(d, null, checkNotNull(successor)))
        }
        check(slot.resetForGeneration(c) { attempts = 0 })
        check(successor?.isActive == true && slot.hasPending())
        slot.cancelForGeneration(gate.generation)
        println("PASS synchronous cancellation callback can install successor without clearing it")
    } finally { pool.shutdownNow(); owner.cancel() }
}
