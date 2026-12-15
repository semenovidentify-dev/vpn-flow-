
fun main() = runBlocking {
    val unreachable: () -> Job? = { error("unexpected wait") }
    val live = { true }
    check(!awaitLoss332(null, 1))
    check(!awaitLoss332(Job().also { it.complete() }, 1))
    check(recoveryReady332(0, unreachable, live, 2_500))
    check(!recoveryReady332(0, unreachable, { false }, 2_500))
    check(recoveryReady332(1, { null }, live, 2_500))
    check(watchdogUpstream332({ "mobile" }, live, unreachable, 2_500) == "mobile")
    check(watchdogUpstream332<String>({ null }, live, { null }, 2_500) == null)
    check(watchdogUpstream332<String>({ null }, { false }, unreachable, 2_500) == null)

    // Replacement lost before the 1.5 s job expires. Complete the Job by
    // events, never by assuming how many ms a particular CI runner takes.
    for (result in listOf("available", "stale", "fallback", "offline")) {
        val loss = Job()
        val entered = CompletableDeferred<Unit>()
        var current = true
        var starts = 0
        val delayed = launch {
            if (recoveryReady332(1, { entered.complete(Unit); loss }, { isActive && current }, 2_500)) starts++
        }
        entered.await()
        check(starts == 0 && !delayed.isCompleted)
        when (result) {
            "available" -> loss.cancel()
            "stale" -> { current = false; loss.complete() }
            "fallback" -> { delayed.cancelAndJoin(); check(loss.isActive); loss.complete() }
            "offline" -> loss.complete() // preserve the normal offline retry
        }
        delayed.join()
        check(starts == if (result == "available" || result == "offline") 1 else 0)
    }

    for (result in listOf("available", "stale", "missing", "cancel")) {
        val loss = Job()
        var current = true
        var upstream: String? = null
        var selects = 0
        val waiting = async(start = CoroutineStart.UNDISPATCHED) {
            watchdogUpstream332({ selects++; upstream }, { current }, { loss }, 2_500)
        }
        check(selects == 1 && !waiting.isCompleted)
        when (result) {
            "available" -> { upstream = "replacement"; loss.cancel() }
            "stale" -> { current = false; loss.complete() }
            "missing" -> loss.complete()
            "cancel" -> {
                waiting.cancelAndJoin()
                check(loss.isActive && selects == 1)
                loss.cancel()
                continue
            }
        }
        check(waiting.await() == upstream)
        check(selects == if (current) 2 else 1)
    }
    val stuck = Job()
    withTimeout(3_000) { check(awaitLoss332(stuck, 2)) }
    check(stuck.isActive)
    stuck.cancel()
    println("OBHODUS_332_RECOVERY_TESTS PASS")
}
