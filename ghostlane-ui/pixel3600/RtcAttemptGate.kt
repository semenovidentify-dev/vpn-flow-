package org.olcbox.app.vpn.service

/** Isolated candidate: one identity per actual RTC start, not per VPN generation. */
internal class RtcAttemptGate {
    class Attempt internal constructor(val generation: Long)
    private val lock = Any()
    @Volatile private var epoch = 0L
    private var current: Attempt? = null
    private var connectedAt = 0L
    private var lastFailureAt = 0L
    private var failureCount = 0

    val generation: Long get() = epoch

    fun advanceGeneration(): Long = synchronized(lock) {
        current = null
        ++epoch
    }

    /** The existing reset time is supplied by the caller; no clock or I/O under lock. */
    fun beginAttempt(expected: Long, now: Long): Attempt? = synchronized(lock) {
        if (epoch != expected) return@synchronized null
        Attempt(expected).also {
            current = it
            resetEvidence(now)
        }
    }

    fun endAttempt(attempt: Attempt): Boolean = synchronized(lock) {
        if (current !== attempt) return@synchronized false
        current = null
        true
    }

    fun markConnected(attempt: Attempt, now: Long): Boolean = synchronized(lock) {
        if (current !== attempt) return@synchronized false
        resetEvidence(now)
        true
    }

    fun noteFailure(attempt: Attempt, now: Long, graceMs: Long, windowMs: Long,
                    threshold: Int): Boolean = synchronized(lock) {
        if (current !== attempt || now - connectedAt < graceMs) return@synchronized false
        failureCount = if (now - lastFailureAt <= windowMs) failureCount + 1 else 1
        lastFailureAt = now
        failureCount >= threshold
    }

    fun isCurrent(attempt: Attempt): Boolean = synchronized(lock) { current === attempt }

    private fun resetEvidence(now: Long) {
        connectedAt = now
        lastFailureAt = 0L
        failureCount = 0
    }
}
