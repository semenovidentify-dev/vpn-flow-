package org.olcbox.app.vpn.service

import kotlinx.coroutines.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.coroutines.coroutineContext

fun main() = runBlocking {
    // Negative control: inline launch can schedule a replacement before the outer assignment.
    val owner = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    try {
        var legacy: Job? = null
        lateinit var replacement: Job
        legacy = owner.launch {
            legacy = null
            replacement = owner.launch { awaitCancellation() }
            legacy = replacement
        }
        check(legacy !== replacement && replacement.isActive)
        replacement.cancel()
        println("REPRO legacy eager launch overwrote pending successor")
        val slot = RecoveryJobSlot()
        lateinit var next: Job
        val first = owner.launch(start = CoroutineStart.LAZY) {
            check(slot.claim(checkNotNull(coroutineContext[Job])))
            next = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
            slot.install(next)
        }
        slot.install(first)
        check(slot.hasPending() && next.isActive)
        check(!slot.claim(first))
        slot.cancelCurrent()
        check(next.isCancelled && !slot.hasPending())
        println("PASS lazy publication preserves successor and cancellation")

        val old = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
        val fresh = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
        slot.install(old)
        slot.install(fresh)
        check(old.isCancelled && !slot.claim(old) && slot.hasPending())
        check(slot.claim(fresh) && !slot.hasPending())
        fresh.cancel()
        println("PASS displaced job cannot claim or clear current slot")

        val pool = Executors.newFixedThreadPool(2)
        try {
            repeat(500) {
                val a = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
                val b = owner.launch(start = CoroutineStart.LAZY) { awaitCancellation() }
                val go = CountDownLatch(1)
                val x = pool.submit { go.await(); slot.install(a) }
                val y = pool.submit { go.await(); slot.install(b) }
                go.countDown()
                x.get(10, TimeUnit.SECONDS); y.get(10, TimeUnit.SECONDS)
                check(slot.hasPending())
                check(listOf(a,b).count { it.isActive } == 1)
                slot.cancelCurrent()
                check(a.isCancelled && b.isCancelled && !slot.hasPending())
            }
        } finally { pool.shutdownNow() }
        println("PASS 500 concurrent installs; exactly one pending job; cancel clears both")
    } finally { owner.cancel() }
}
