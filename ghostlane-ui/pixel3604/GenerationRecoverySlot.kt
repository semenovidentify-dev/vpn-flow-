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
        if (!gate.withOwner(generation, attempt) { previous = current.getAndSet(entry) }) {
            job.cancel()
            return false
        }
        previous?.job?.cancel()
        job.start()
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
        var removed: Entry? = null
        gate.withOwner(generation, null) {
            val entry = current.get()
            if (entry != null && entry.generation == generation && current.compareAndSet(entry, null)) removed = entry
        }
        removed?.job?.cancel()
    }

    /** Call after a generation/attempt transition; never retire a newly published owner. */
    fun retireObsolete() {
        val entry = current.get() ?: return
        if (!gate.withOwner(entry.generation, entry.attempt) {} && current.compareAndSet(entry, null)) entry.job.cancel()
    }

    fun hasPending(): Boolean {
        val entry = current.get() ?: return false
        var pending = false
        gate.withOwner(entry.generation, entry.attempt) {
            pending = current.get() === entry && !entry.job.isCompleted && !entry.job.isCancelled
        }
        return pending
    }
}
