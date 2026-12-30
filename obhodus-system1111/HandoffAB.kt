package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.service.engine.AwgDirectPolicy366
import org.olcbox.app.vpn.service.engine.AwgDirectStall367

// Run alongside the 1.1.10 class, renamed in the scratch directory only.
// Synthetic time checks decisions and requested waits, not phone performance.
fun main() {
    verifyWrapper()
    val lock = Any()
    var published = 0
    check(!SessionPolicy37.commit(lock, 1, { 2L }, { false }) { published++ })
    check(!SessionPolicy37.commit(lock, 2, { 2L }, { true }) { published++ })
    check(SessionPolicy37.commit(lock, 2, { 2L }, { false }) { published++ })
    check(published == 1)
    var recoveredBefore = 0
    var recoveredAfter = 0
    repeat(1000) { i ->
        val epoch = i.toLong() + 1
        val old = PriorNetworkLossFence359<String, Int>()
        val now = NetworkLossFence359<String, Int>()
        old.advance(epoch)
        now.advance(epoch)
        val a = PriorNetworkLossFence359.Loss("wifi", epoch)
        val b = NetworkLossFence359.Loss("wifi", epoch, validationOnly = true)
        check(old.install(a, i).accepted && now.install(b, i).accepted)
        if (old.canSelectReturned(epoch, a, "wifi")) recoveredBefore++
        if (now.canSelectReturned(epoch, b, "wifi", revalidated = true)) recoveredAfter++
        check(!now.canSelectReturned(epoch, b, "wifi", revalidated = false))
        val hard = NetworkLossFence359.Loss("wifi", epoch)
        check(now.install(hard, i + 1).previous == i)
        check(!now.install(b, i + 2).accepted)
        check(!now.canSelectReturned(epoch, b, "wifi", true))
        check(!now.canSelectReturned(epoch, hard, "wifi", true))
        now.noteAvailable(epoch, hard, "wifi")
        check(now.canSelectReturned(epoch, hard, "wifi", true))
        check(!now.canSelectReturned(epoch, hard, "lte", true))
        check(now.advance(epoch + 1) == i + 1)
        check(!now.canSelectReturned(epoch, hard, "wifi", true))
    }
    check(recoveredBefore == 0 && recoveredAfter == 1000)
    println("REVALIDATION_SIMULATED 1000 epochs before=$recoveredBefore after=$recoveredAfter stale_accepted=0")
    for (elapsed in listOf(0L, 75L, 299L, 300L, 4500L)) {
        val delayAfter = remainingHandoff1111(true, 1, elapsed + 1, 300L)
        check(delayAfter + elapsed == maxOf(300L, elapsed))
        println("HANDOFF_SIMULATED join_ms=$elapsed old_wait_ms=300 new_wait_ms=$delayAfter")
    }
}

// Pure Android wrapper checks. No VPN keys, real clocks or native AWG code.
private fun verifyWrapper() {
    var tested = 0
    val bits = listOf(true, false)
    for (api in listOf(28, 29, 37)) for (global in bits) for (rules in bits)
    for (youtube in bits) for (lock in bits) {
        check(AwgDirectPolicy366.eligible(api, global, rules, youtube, lock) ==
            (api >= 29 && global && !rules && !youtube && !lock))
        tested++
    }
    val health = AwgDirectStall367()
    var reads = 0
    var mono = 0L
    var wall = 1_000_000L
    fun sample(tx: Long, rx: Long, age: Long = 300_000L): Boolean {
        mono += 15_000
        wall += 15_000
        return health.observe(tx, rx, mono, wall) { reads++; wall - age }
    }
    repeat(240) { check(!sample(0, 0)) }
    check(reads == 0)
    check(!sample(1, 0) && !sample(2, 0) && !sample(3, 0, 500))
    check(reads == 1)
    check(!sample(4, 1))
    check(!sample(5, 1) && !sample(6, 1))
    wall += 120_000L
    check(!sample(7, 1))
    check(!sample(8, 1) && !sample(9, 1))
    check(sample(10, 1))
    check(!sample(0, 0))
    check(reads == 2)
    println("AWG_WRAPPER_ONLY policies=$tested simulated_idle_ticks=240 idle_handshake_reads=0 clock_reset_and_stall_pass")
}
