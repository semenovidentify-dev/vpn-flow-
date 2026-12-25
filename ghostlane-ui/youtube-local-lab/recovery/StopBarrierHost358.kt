package org.olcbox.app.vpn.service

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.util.concurrent.CopyOnWriteArrayList

fun main()=runBlocking {
    val gate=StartupAbortGate358(this,Dispatchers.IO)
    check(gate.queue(false){error("unexpected abort")} == null)
    val entered=CompletableDeferred<Unit>()
    val release=CompletableDeferred<Unit>()
    val log=CopyOnWriteArrayList<String>()
    val first=gate.queue(true){log.add("old-stop");entered.complete(Unit);release.await();log.add("old-ended")}!!
    withTimeout(2_000){entered.await()}
    val second=gate.queue(true){log.add("second-stop")}!!
    val waiter=launch{if(awaitStartupAbort358(second,2_000))log.add("new-start")}
    check(!awaitStartupAbort358(first,30)) { "native wait returned before stop ended" }
    check(first.isActive && second.isActive)
    check(log==listOf("old-stop"))
    check(gate.queue(false){error("unexpected abort")}===second)
    release.complete(Unit)
    withTimeout(2_000){waiter.join()}
    check(log==listOf("old-stop","old-ended","second-stop","new-start"))
    println("OBHODUS_358_SERIALIZED_STOP_HOST_PASS")
}
