package org.olcbox.app.vpn.service

import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.Job

/** Candidate replacement for 3603. Job cancellation/start stays outside the health monitor. */
internal class GenerationRecoverySlot(private val gate: RtcAttemptGate) {
    private class Entry(val generation: Long, val attempt: RtcAttemptGate.Attempt?, val job: Job)
    private val current = AtomicReference<Entry?>(null)

    fun install(generation: Long, attempt: RtcAttemptGate.Attempt?, job: Job): Boolean {
        val entry = Entry(generation, attempt, job)
        var previous: Entry? = null
        var admitted = false
        if (!gate.withOwner(generation, attempt) {
            // Only a new lazy recovery may replace a pending one. A job
            // cancelled by its parent before admission must not evict it.
            if (current.get()?.job !== job && !job.isActive && !job.isCompleted && !job.isCancelled) {
                previous = current.getAndSet(entry)
                admitted = true
            }
        }) {
            job.cancel()
            return false
        }
        if (!admitted) return false
        previous?.job?.cancel()
        if (!job.start()) {
            // Cancellation can still win after admission. Do not retain a
            // dead entry or remove a successor installed in the meantime.
            current.compareAndSet(entry, null)
            return false
        }
        return true
    }

    fun claim(generation: Long, attempt: RtcAttemptGate.Attempt?, job: Job): Boolean {
        var claimed = false
        gate.withOwner(generation, attempt) {
            val entry = current.get()
            if (entry != null && entry.generation == generation && entry.attempt === attempt && entry.job === job && job.isActive) {
                claimed = current.compareAndSet(entry, null)
            }
        }
        return claimed
    }

    fun cancelForGeneration(generation: Long) {
        resetForGeneration(generation) {}
    }

    /** Clear only the owning generation's in-memory retry state and pending job.
     * The callback must not perform I/O, cancellation, or coroutine scheduling.
     */
    fun resetForGeneration(generation: Long, reset: () -> Unit): Boolean {
        var removed: Entry? = null
        val accepted = gate.withOwner(generation, null) {
            reset()
            val entry = current.get()
            if (entry != null && entry.generation == generation && current.compareAndSet(entry, null)) removed = entry
        }
        removed?.job?.cancel()
        return accepted
    }

    /** Call after a generation/attempt transition; never retire a newly published owner. */
    fun retireObsolete() {
        val removed = gate.readOwner { generation, attempt ->
            val entry = current.get()
            if (entry != null && (entry.generation != generation ||
                    (entry.attempt != null && entry.attempt !== attempt)) &&
                current.compareAndSet(entry, null)) entry else null
        }
        removed?.job?.cancel()
    }

    fun hasPending(): Boolean = gate.readOwner { generation, attempt ->
        val entry = current.get()
        entry != null && entry.generation == generation &&
            (entry.attempt == null || entry.attempt === attempt) &&
            !entry.job.isCompleted && !entry.job.isCancelled
    }
}
