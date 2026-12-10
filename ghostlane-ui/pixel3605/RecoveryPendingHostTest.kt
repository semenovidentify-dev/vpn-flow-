package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

fun main() {
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    fun lazyJob() = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
    val gate = RtcAttemptGate()
    val slot = GenerationRecoverySlot(gate)
    try {
        repeat(100) {
            val g = gate.advanceGeneration()
            val first = lazyJob()
            check(slot.install(g, null, first))
            val next = lazyJob()
            val result = AtomicReference<Boolean?>(null)
            val failure = AtomicReference<Throwable?>(null)
            val reader = Thread {
                try { result.set(slot.hasPending()) }
                catch (t: Throwable) { failure.set(t) }
            }
            // Deliberately hold the ownership monitor in this test to force
            // a query to wait while an already pending job is replaced.
            check(gate.withOwner(g, null) {
                reader.start()
                val limit = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
                while (reader.state != Thread.State.BLOCKED && reader.isAlive && System.nanoTime() < limit) Thread.yield()
                check(reader.state == Thread.State.BLOCKED) { "reader did not reach monitor" }
                check(slot.install(g, null, next))
                check(first.isCancelled && next.isActive)
            })
            reader.join(5000)
            check(!reader.isAlive)
            failure.get()?.let { throw it }
            check(result.get() == true) { "false no-pending result during replacement" }
            slot.cancelForGeneration(g)
            check(!slot.hasPending())
        }
        println("PASS 100 forced pending-query/replacement interleavings")
        val g = gate.advanceGeneration()
        val attempt = checkNotNull(gate.beginAttempt(g, 1000))
        val j = lazyJob()
        check(slot.install(g, attempt, j))
        check(slot.hasPending())
        val next = checkNotNull(gate.beginAttempt(g, 2000))
        check(!slot.hasPending())
        slot.retireObsolete()
        check(j.isCancelled)
        val fresh = lazyJob()
        check(slot.install(g, next, fresh))
        check(slot.hasPending())
        gate.advanceGeneration()
        check(!slot.hasPending())
        slot.retireObsolete()
        check(fresh.isCancelled)
        println("PASS stale attempts and stale generations are not pending")
    } finally { owner.cancel() }
}
