#!/usr/bin/env python3
"""344 startup-only verification timing and bounded stagger; no transport race."""
from pathlib import Path
import sys
ROOT=Path(sys.argv[1]).resolve()
HERE=Path(__file__).resolve().parent
COMMON=ROOT/"sharedUI/src/commonMain/kotlin/org/olcbox/app"
ANDROID=ROOT/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
JVMTEST=ROOT/"sharedUI/src/jvmTest/kotlin/org/olcbox/app"
def one(s,a,b):
    assert s.count(a)==1,(a[:180],s.count(a))
    return s.replace(a,b,1)

p=COMMON/"net/TunnelVerifier.kt"
s=p.read_text()
s=one(s,"import io.ktor.client.HttpClient",
    "import kotlinx.coroutines.async\nimport kotlinx.coroutines.cancelAndJoin\nimport io.ktor.client.HttpClient")
s=one(s,"        onFailure: (ProbeFailure) -> Unit = {}\n    ): TunnelExit? {",
    """        onFailure: (ProbeFailure) -> Unit = {},
        startupHedge: Boolean = false,
        hedgeDelayMs: Long = 1_000L,
        onStartupPhase: (String) -> Unit = {}
    ): TunnelExit? {""")
s=one(s,"        return try {\n            // SOCKS credentials",
    """        val started344 = TimeSource.Monotonic.markNow()
        fun phase344(stage: String) {
            if (startupHedge) onStartupPhase("$stage elapsed_ms=${started344.elapsedNow().inWholeMilliseconds}")
        }
        return try {
            // SOCKS credentials""")
s=one(s,"            withProxyAuthentication(proxy) { firstAnswer(client, probeUrls, onFailure) }",
    """            phase344("auth_wait")
            withProxyAuthentication(proxy) {
                phase344("auth_acquired")
                if (startupHedge) staggeredStartup344(client, probeUrls, timeoutMs, hedgeDelayMs, onFailure, ::phase344)
                else firstAnswer(client, probeUrls, onFailure)
            }""")
s=one(s,"    /** What an exception says, and what stands behind it when that says more. */",
    (HERE/"StartupVerifier344.txt").read_text()+"\n    /** What an exception says, and what stands behind it when that says more. */")
p.write_text(s)

# Apply only AFTER 343 AUTO admission fixture/source overlay. All existing
# Connected gates remain; logs are emitted on connection attempts, not the
# watchdog. Monotonic elapsed times and finite phase labels only.
p=ANDROID/"vpn/service/OlcboxVpnService.kt"
s=p.read_text()
a=s.index("    private suspend fun startFullTunnel(")
b=s.index("    /**\n     * Ask the internet",a)
part=s[a:b]
part=one(part,"        val admission = startTransport(location, upstream, requestedGeneration, setErrorOnFailure = !retries)",
    """        val startupAt344 = android.os.SystemClock.elapsedRealtime()
        fun phase344(stage: String) = addLog("Startup phase $stage elapsed_ms=${android.os.SystemClock.elapsedRealtime() - startupAt344}")
        phase344("transport_start")
        val admission = startTransport(location, upstream, requestedGeneration, setErrorOnFailure = !retries)""")
part=one(part,"        coroutineContext.ensureActive()\n        if (requestedGeneration != generation) return\n\n        if (connectionMode",
    """        coroutineContext.ensureActive()
        if (requestedGeneration != generation) return
        phase344("engine_ready")

        if (connectionMode""")
part=one(part,"            val proxyExit = admittedExit(admission)",
    """            phase344("verify_enter")
            val proxyExit = admittedExit(admission)
            phase344(if (proxyExit != null) "verify_success" else "verify_failed")""")
part=one(part,"        val spec = currentTunSpec()",
    """        phase344("tun_begin")
        val spec = currentTunSpec()""")
part=one(part,"        if (!adoptInterface(pfd, spec, requestedGeneration)) return\n        if (!startTun2socks",
    """        if (!adoptInterface(pfd, spec, requestedGeneration)) return
        phase344("tun_adopted")
        if (!startTun2socks""")
part=one(part,"        val exit = admittedExit(admission)",
    """        phase344("hev_start_returned")
        phase344("verify_enter")
        val exit = admittedExit(admission)
        phase344(if (exit != null) "verify_success" else "verify_failed")""")
s=s[:a]+part+s[b:]
a=s.index("    private suspend fun verifyTunnel(): TunnelExit?")
b=s.index("\n    private fun logUnverifiedTunnel",a)
part=s[a:b]
part=one(part,"            password = password\n        )",
    """            password = password,
            startupHedge = true,
            onStartupPhase = { stage -> addLog("Startup verify $stage") }
        )""")
s=s[:a]+part+s[b:]
p.write_text(s)

# Actual JVM OkHttp + authenticated SOCKS test suite, not a pure mock.
p=JVMTEST/"net/TunnelVerifierProxyTest.kt"
s=p.read_text()
s=one(s,"import kotlinx.coroutines.runBlocking",
    """import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeout
import java.util.concurrent.atomic.AtomicInteger
import java.util.Collections""")
s=one(s,'    private fun traceServer(body: String): HttpServer =',
    '    private fun traceServer(body: String, requests: AtomicInteger? = null, delayMs: Long = 0, status: Int = 200): HttpServer =')
s=one(s,'                val bytes = body.toByteArray()\n                exchange.sendResponseHeaders(200, bytes.size.toLong())',
    '''                requests?.incrementAndGet()
                if (delayMs > 0) Thread.sleep(delayMs)
                val bytes = body.toByteArray()
                exchange.sendResponseHeaders(status, bytes.size.toLong())''')
s=one(s,"    @Test\n    fun aDeadProxyReadsAsNoTraffic()",
    (HERE/"StartupVerifierTests344.txt").read_text()+"\n    @Test\n    fun aDeadProxyReadsAsNoTraffic()")
p.write_text(s)
print("OBHODUS_344_STARTUP_VERIFIER_SOURCE PASS")
