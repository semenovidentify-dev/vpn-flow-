package org.olcbox.app.vpn.service

/** Candidate for 317: serialize generation transitions and RTC evidence only.
 * No network I/O, logging, coroutine scheduling or recovery inside the monitor.
 */
internal class RtcHealthGate {
    private val lock = Any()
    @Volatile private var epoch = 0L
    private var initialized = false
    private var lastConnectedAtMs = 0L
    private var lastFailureAtMs = 0L
    private var failureCount = 0

    val generation: Long get() = epoch

    fun advanceGeneration(): Long = synchronized(lock) {
        initialized = false
        ++epoch
    }

    fun markConnected(expected: Long, now: Long): Boolean = synchronized(lock) {
        if (epoch != expected) return@synchronized false
        initialized = true
        lastConnectedAtMs = now
        lastFailureAtMs = 0L
        failureCount = 0
        true
    }

    fun noteFailure(expected: Long, now: Long, graceMs: Long, windowMs: Long,
                    threshold: Int): Boolean = synchronized(lock) {
        if (epoch != expected || !initialized || now - lastConnectedAtMs < graceMs) return@synchronized false
        failureCount = if (now - lastFailureAtMs <= windowMs) failureCount + 1 else 1
        lastFailureAtMs = now
        failureCount >= threshold
    }
}
