package org.olcbox.app.vpn.service

import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

fun main() {
    fun RtcAttemptGate.fail(a: RtcAttemptGate.Attempt, t: Long, threshold: Int = 3) =
        noteFailure(a, t, 2500, 6000, threshold)
    // Timestamp sampled before acquiring the monitor may arrive late.
    val ordering = RtcAttemptGate()
    val ordered = checkNotNull(ordering.beginAttempt(ordering.advanceGeneration(), 10000))
    check(!ordering.fail(ordered, 17000))
    check(ordering.markConnected(ordered, 16000)) // current token, but late mark must not erase newer failure
    check(!ordering.fail(ordered, 16500)) // late failure must not increase streak
    check(!ordering.fail(ordered, 18000))
    check(ordering.fail(ordered, 18000)) // equal-ms distinct events retain behavior
    check(ordering.markConnected(ordered, 20000))
    check(!ordering.fail(ordered, 19999, 1))
    check(!ordering.fail(ordered, 22499, 1))
    check(ordering.fail(ordered, 22500, 1))
    val replacement = checkNotNull(ordering.beginAttempt(ordered.generation, 24000))
    check(!ordering.markConnected(ordered, 90000)) // no mutation of new attempt's watermark
    check(ordering.fail(replacement, 26500, 1))
    println("PASS monotonic sample ordering and same-ms events")

    val gate = RtcAttemptGate()
    val g = gate.advanceGeneration()
    val old = checkNotNull(gate.beginAttempt(g, 10000))
    check(!gate.fail(old, 12500)); check(!gate.fail(old, 13000))
    val next = checkNotNull(gate.beginAttempt(g, 20000))
    check(old !== next && old.generation == next.generation)
    check(!gate.fail(old, 22500, 1))
    check(!gate.markConnected(old, 23000))
    check(!gate.endAttempt(old))
    check(!gate.fail(next, 22499, 1))
    check(!gate.fail(next, 22500)); check(!gate.fail(next, 23000)); check(gate.fail(next, 23500))
    check(!gate.fail(next, 29501))
    check(gate.endAttempt(next)); check(!gate.isCurrent(next))
    check(!gate.markConnected(next, 30000)); check(!gate.fail(next, 40000, 1))
    val g2 = gate.advanceGeneration()
    check(gate.beginAttempt(g, 40000) == null)
    val a = checkNotNull(gate.beginAttempt(g2, 40000))
    gate.advanceGeneration()
    check(!gate.isCurrent(a) && !gate.fail(a, 50000, 1))
    println("PASS same-generation replacement, stale close, generation change, grace and window")

    val pool = Executors.newFixedThreadPool(2)
    try {
        repeat(500) {
            val epoch = gate.advanceGeneration()
            val stale = checkNotNull(gate.beginAttempt(epoch, 10000))
            val fresh = checkNotNull(gate.beginAttempt(epoch, 20000))
            val go = CountDownLatch(1)
            val one = pool.submit {
                go.await()
                repeat(20) {
                    check(!gate.markConnected(stale, 23000))
                    check(!gate.fail(stale, 23000, 1))
                    check(!gate.endAttempt(stale))
                }
            }
            val two = pool.submit {
                go.await()
                check(!gate.fail(fresh, 22500))
                check(!gate.fail(fresh, 23000))
                check(gate.fail(fresh, 23500))
                check(gate.isCurrent(fresh))
            }
            go.countDown()
            one.get(10, TimeUnit.SECONDS); two.get(10, TimeUnit.SECONDS)
        }
        println("PASS 500 concurrent replacements; 30000 stale operations rejected")
    } finally { pool.shutdownNow() }
}
