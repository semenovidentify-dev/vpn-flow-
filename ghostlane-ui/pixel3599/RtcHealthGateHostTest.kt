package org.olcbox.app.vpn.service

import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

fun main() {
    fun RtcHealthGate.fail(g: Long, t: Long, threshold: Int = 3) =
        noteFailure(g, t, 2500, 6000, threshold)
    val unready = RtcHealthGate()
    check(!unready.fail(unready.generation, 10000, 1)) // no generation initialized
    val first = unready.advanceGeneration()
    check(unready.markConnected(first, 10000))
    check(!unready.fail(first, 12500))
    check(!unready.fail(first, 13000))
    val next = unready.advanceGeneration()
    check(!unready.fail(next, 13500)) // must not inherit previous streak
    check(!unready.fail(next, 50000, 1)) // still uninitialized, even after grace
    check(!unready.markConnected(first, 50000))
    check(!unready.fail(next, 52500, 1)) // stale mark cannot initialize new generation
    check(unready.markConnected(next, 60000))
    check(!unready.fail(next, 62499, 1))
    check(unready.fail(next, 62500, 1))
    println("PASS new generation rejects failures until initialized by current mark")

    val gate = RtcHealthGate()
    val a = gate.advanceGeneration()
    check(gate.markConnected(a, 10000))
    check(!gate.fail(a, 12499))
    check(!gate.fail(a, 12500))
    check(!gate.fail(a, 13000))
    check(gate.fail(a, 13500))
    check(!gate.fail(a, 19501)) // window expired by 1ms
    val b = gate.advanceGeneration()
    check(gate.markConnected(b, 20000))
    check(!gate.fail(b, 22500))
    check(!gate.markConnected(a, 23000)) // old connection cannot erase current evidence
    check(!gate.fail(a, 23000, 1))
    check(!gate.fail(b, 23000))
    check(gate.fail(b, 23500))
    println("PASS grace/window/stale-mark/stale-failure")

    val pool = Executors.newFixedThreadPool(8)
    try {
        val ids = java.util.concurrent.ConcurrentHashMap.newKeySet<Long>()
        val start = CountDownLatch(1)
        val done = CountDownLatch(8)
        repeat(8) { pool.execute {
            start.await()
            repeat(1000) { ids.add(gate.advanceGeneration()) }
            done.countDown()
        } }
        start.countDown()
        check(done.await(10, TimeUnit.SECONDS))
        check(ids.size == 8000 && gate.generation == b + 8000)
        println("PASS 8000 concurrent generation advances, no duplicate IDs")

        repeat(250) {
            val old = gate.advanceGeneration()
            check(gate.markConnected(old, 30000))
            val current = gate.advanceGeneration()
            check(gate.markConnected(current, 40000))
            val releases = AtomicInteger()
            val go = CountDownLatch(1)
            val stale = pool.submit { go.await(); repeat(20) {
                if (gate.markConnected(old, 43000)) releases.incrementAndGet()
                if (gate.fail(old, 43000, 1)) releases.incrementAndGet()
            } }
            val fresh = pool.submit { go.await(); check(!gate.fail(current, 42500)); check(!gate.fail(current, 43000)); check(gate.fail(current, 43500)) }
            go.countDown()
            stale.get(10, TimeUnit.SECONDS)
            fresh.get(10, TimeUnit.SECONDS)
            check(releases.get() == 0)
        }
        println("PASS 250 concurrent stale/current evidence trials; 10000 stale mutations rejected")
    } finally { pool.shutdownNow() }
}
