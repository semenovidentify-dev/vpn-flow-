package org.olcbox.app.vpn.service

import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.Job

/** Owns only the scheduled recovery job, never the service lifecycle. */
internal class RecoveryJobSlot {
    private val current = AtomicReference<Job?>(null)

    // A registered lazy job counts as pending before start() is dispatched.
    fun hasPending(): Boolean = current.get()?.let { !it.isCompleted && !it.isCancelled } == true

    /** The caller creates a LAZY coroutine, so its body cannot precede publication. */
    fun install(job: Job) {
        current.getAndSet(job)?.cancel()
        job.start()
    }

    fun cancelCurrent() {
        current.getAndSet(null)?.cancel()
    }

    /** A displaced job must not clear its successor or request recovery. */
    fun claim(job: Job): Boolean = job.isActive && current.compareAndSet(job, null)
}
