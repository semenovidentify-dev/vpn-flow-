package org.olcbox.app.vpn

import java.util.concurrent.atomic.AtomicReference

/** An explicit update is meaningful only on the current service. Never
 * create a service, re-deliver an old intent, or retain an old activity. */
internal class UpdateSlot368 {
    private class Entry(val owner: Any, val start: () -> Boolean)
    private val current = AtomicReference<Entry?>(null)
    fun attach(owner: Any, start: () -> Boolean) { current.set(Entry(owner, start)) }
    fun detach(owner: Any) {
        val entry = current.get() ?: return
        if (entry.owner === owner) current.compareAndSet(entry, null)
    }
    fun request(): Boolean = current.get()?.start?.invoke() == true
}
