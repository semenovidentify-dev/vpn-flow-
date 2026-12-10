package org.olcbox.app.vpn.service

import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

fun main() {
    val gate = RtcAttemptGate()
    val a = gate.advanceGeneration()
    val aa = checkNotNull(gate.beginAttempt(a, 1000))
    // Legacy check/use: cleanup advances after check but before unconditional start.
    check(gate.isCurrent(aa))
    val stopped = gate.advanceGeneration()
    val legacy = gate.advanceGeneration()
    check(legacy == stopped + 1)
    println("REPRO unconditional start advances generation after stale precheck")
    check(gate.advanceIfOwned(a, aa) == null && gate.generation == legacy)
    val t1 = checkNotNull(gate.beginAttempt(legacy, 2000))
    val t2 = checkNotNull(gate.beginAttempt(legacy, 3000))
    check(gate.advanceIfOwned(legacy, t1) == null && gate.isCurrent(t2))
    val next = checkNotNull(gate.advanceIfOwned(legacy, t2))
    check(next == legacy + 1 && !gate.isCurrent(t2))
    check(gate.advanceIfOwned(legacy, null) == null)
    check(gate.advanceIfOwned(next, null) == next + 1)
    println("PASS stale generation, stale same-generation attempt, valid owner and non-RTC owner")
    val pool = Executors.newFixedThreadPool(2)
    try {
        repeat(500) {
            val g = gate.advanceGeneration()
            val t = checkNotNull(gate.beginAttempt(g, 1000))
            val go = CountDownLatch(1)
            val winners = AtomicInteger()
            val jobs = List(2) { pool.submit { go.await(); if (gate.advanceIfOwned(g, t) != null) winners.incrementAndGet() } }
            go.countDown()
            jobs.forEach { it.get(10, TimeUnit.SECONDS) }
            check(winners.get() == 1 && gate.generation == g + 1 && !gate.isCurrent(t))
        }
        println("PASS 500 simultaneous recovery reservations, exactly one winner")
    } finally { pool.shutdownNow() }
}
