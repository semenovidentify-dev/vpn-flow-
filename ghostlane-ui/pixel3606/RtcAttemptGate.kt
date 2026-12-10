package org.olcbox.app.vpn.service

/** Isolated candidate: one identity per actual RTC start, not per VPN generation. */
internal class RtcAttemptGate {
    class Attempt internal constructor(val generation: Long)
    private val lock = Any()
    @Volatile private var epoch = 0L
    private var current: Attempt? = null
    private var lastObservedAt = 0L
    private var connectedAt = 0L
    private var lastFailureAt = 0L
    private var failureCount = 0

    val generation: Long get() = epoch

    fun advanceGeneration(): Long = synchronized(lock) {
        current = null
        ++epoch
    }

    /** Linearize a recovery's generation reservation before service side effects. */
    fun advanceIfOwned(expected: Long, attempt: Attempt?): Long? = synchronized(lock) {
        if (epoch != expected || (attempt != null && current !== attempt)) return@synchronized null
        current = null
        ++epoch
    }

    /** The existing reset time is supplied by the caller; no clock or I/O under lock. */
    fun beginAttempt(expected: Long, now: Long): Attempt? = synchronized(lock) {
        if (epoch != expected) return@synchronized null
        Attempt(expected).also {
            current = it
            lastObservedAt = now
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
        // The token is still current; a late observation is a no-op, not a
        // superseded start. Keep the readiness caller's ownership contract.
        if (now < lastObservedAt) return@synchronized true
        lastObservedAt = now
        resetEvidence(now)
        true
    }

    fun noteFailure(attempt: Attempt, now: Long, graceMs: Long, windowMs: Long,
                    threshold: Int): Boolean = synchronized(lock) {
        // The caller samples elapsedRealtime before entering this monitor.
        // Never allow an older observation to rewind or reset newer evidence.
        if (current !== attempt || now < lastObservedAt) return@synchronized false
        lastObservedAt = now
        if (now - connectedAt < graceMs) return@synchronized false
        failureCount = if (now - lastFailureAt <= windowMs) failureCount + 1 else 1
        lastFailureAt = now
        failureCount >= threshold
    }

    fun isCurrent(attempt: Attempt): Boolean = synchronized(lock) { current === attempt }

    /** Read ownership and related in-memory state in one monitor acquisition. */
    fun <T> readOwner(read: (Long, Attempt?) -> T): T = synchronized(lock) {
        read(epoch, current)
    }

    /** Only bounded in-memory ownership changes; never cancel/start jobs here. */
    fun withOwner(expected: Long, attempt: Attempt?, action: () -> Unit): Boolean = synchronized(lock) {
        if (epoch != expected || (attempt != null && current !== attempt)) return@synchronized false
        action()
        true
    }

    private fun resetEvidence(now: Long) {
        connectedAt = now
        lastFailureAt = 0L
        failureCount = 0
    }
}
