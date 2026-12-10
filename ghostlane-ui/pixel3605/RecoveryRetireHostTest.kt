package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

fun main() {
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    fun lazyJob() = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
    val gate = RtcAttemptGate()
    val slot = GenerationRecoverySlot(gate)
    try {
        repeat(100) {
            val g = gate.advanceGeneration()
            val first = lazyJob()
            check(slot.install(g, null, first))
            val next = lazyJob()
            val failure = AtomicReference<Throwable?>(null)
            val reader = Thread {
                try { slot.retireObsolete() }
                catch (t: Throwable) { failure.set(t) }
            }
            check(gate.withOwner(g, null) {
                reader.start()
                val limit = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
                while (reader.state != Thread.State.BLOCKED && reader.isAlive && System.nanoTime() < limit) Thread.yield()
                check(reader.state == Thread.State.BLOCKED) { "retirement did not reach monitor" }
                check(slot.install(g, null, next))
                check(first.isCancelled && next.isActive)
                gate.advanceGeneration()
            })
            reader.join(5000)
            check(!reader.isAlive)
            failure.get()?.let { throw it }
            check(next.isCancelled) { "obsolete replacement survived retirement" }
            check(!slot.hasPending())
        }
        println("PASS 100 forced retirement/replacement/generation interleavings")
        val g = gate.advanceGeneration()
        val old = checkNotNull(gate.beginAttempt(g, 1000))
        val stale = lazyJob()
        check(slot.install(g, old, stale))
        val fresh = checkNotNull(gate.beginAttempt(g, 2000))
        slot.retireObsolete()
        check(stale.isCancelled)
        val live = lazyJob()
        check(slot.install(g, fresh, live))
        slot.retireObsolete()
        check(live.isActive && slot.hasPending())
        gate.advanceGeneration()
        slot.retireObsolete()
        check(live.isCancelled)
        println("PASS attempt retirement preserves current owner")
        val a = gate.advanceGeneration()
        val j = lazyJob()
        check(slot.install(a, null, j))
        gate.advanceGeneration()
        var successor: Job? = null
        j.invokeOnCompletion {
            val b = gate.generation
            successor = lazyJob()
            check(slot.install(b, null, checkNotNull(successor)))
        }
        slot.retireObsolete()
        check(j.isCancelled && successor?.isActive == true && slot.hasPending())
        slot.cancelForGeneration(gate.generation)
        println("PASS cancellation callback can install a successor")
    } finally { owner.cancel() }
}
