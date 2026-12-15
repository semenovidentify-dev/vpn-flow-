// Only an overlapping onLost owns this grace. Its completion, cancellation by
// onAvailable, or one bounded timeout permits a fresh decision. Never cancel it
// from this waiter. An immediate RTC/bridge fault does not use this path.
private suspend fun awaitLoss332(loss: Job?, maxMs: Long): Boolean {
    if (loss?.isActive != true) return false
    withTimeoutOrNull(maxMs) { loss.join() }
    return true
}

private suspend fun <T : Any> watchdogUpstream332(
    select: () -> T?,
    current: () -> Boolean,
    pending: () -> Job?,
    maxMs: Long
): T? {
    val first = select()
    if (first != null || !current() || !awaitLoss332(pending(), maxMs)) return first
    return if (current()) select() else null
}

private suspend fun recoveryReady332(
    delayMs: Long,
    pending: () -> Job?,
    current: () -> Boolean,
    maxMs: Long
): Boolean {
    if (delayMs > 0L) {
        delay(delayMs)
        if (!current()) return false
        awaitLoss332(pending(), maxMs)
    }
    return current()
}
