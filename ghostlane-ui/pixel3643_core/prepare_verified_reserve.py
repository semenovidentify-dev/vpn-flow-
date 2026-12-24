#!/usr/bin/env python3
"""Audit-only, apply after 342: advance AUTO when RTC is ready but carries no traffic.

Manual/one-provider start keeps the original later SOCKS verification. For a
non-final candidate only, verify its SOCKS traffic before accepting it; move a
success result to the original caller so it never probes the same candidate twice.
No native, protocol, route, or timeout change. Refuse non-342 service anchors.
"""
from pathlib import Path
import sys

SERVICE = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"

def one(s, a, b):
    assert s.count(a) == 1, (a[:100], s.count(a))
    return s.replace(a,b,1)

def apply(root):
    p = Path(root) / SERVICE
    old = p.read_text()
    start = old.index("    private suspend fun startTransport(")
    end = old.index("\n    /**\n     * A loopback port", start)
    body = old[start:end]
    body = one(body, "): Boolean {", "): TransportAdmission? {")
    body = one(body,
        "return engine.start(location, upstream, requestedGeneration, setErrorOnFailure)",
        """return if (engine.start(location, upstream, requestedGeneration, setErrorOnFailure))
                    TransportAdmission() else null""")
    body = one(body, "            val ready = planner.start(plan, { requestedGeneration == generation })",
               """            var verifiedExit: TunnelExit? = null
            val ready = planner.start(plan, { requestedGeneration == generation })""")
    body = one(body, "                engine.start(next, upstream, requestedGeneration, last && setErrorOnFailure)",
               """                val started = engine.start(next, upstream, requestedGeneration, last && setErrorOnFailure)
                coroutineContext.ensureActive()
                if (requestedGeneration != generation) false
                else if (!started || last) started else {
                    // Engine readiness means a listening local SOCKS socket,
                    // not that the remote exit answers. Only AUTO can have
                    // a non-final candidate. Use the existing verifier.
                    val exit = verifyTunnel()
                    coroutineContext.ensureActive()
                    if (requestedGeneration != generation) false
                    else if (exit != null) {
                        verifiedExit = exit
                        true
                    } else {
                        logUnverifiedTunnel("RTC " + next.bypassProvider)
                        stopMobileAndWait()
                        coroutineContext.ensureActive()
                        if (requestedGeneration == generation) unbindProcessFromNetwork()
                        false
                    }
                }""")
    body = one(body, "            return ready", "            return if (ready) TransportAdmission(verifiedExit) else null")
    body += """
    private data class TransportAdmission(val verifiedExit: TunnelExit? = null)

    // Verification is through the local SOCKS endpoint, not through HEV.
    // If AUTO already verified a non-final candidate, do not repeat the
    // request after bridge/interface setup; still refuse a stopped engine.
    private suspend fun admittedExit(admission: TransportAdmission): TunnelExit? {
        val early = admission.verifiedExit ?: return verifyTunnel()
        return early.takeIf { isActiveTransportRunning() }
    }
"""
    s = old[:start] + body + old[end:]
    s = one(s, "        if (startTransport(location, upstream, requestedGeneration, setErrorOnFailure = false)) {",
            """        val admission = startTransport(location, upstream, requestedGeneration, setErrorOnFailure = false)
        if (admission != null) {""")
    s = one(s, """            val exit = verifyTunnel()
            if (requestedGeneration != generation) return
            if (exit == null) {
                // Said before another line is tried""",
            """            val exit = admittedExit(admission)
            if (requestedGeneration != generation) return
            if (exit == null) {
                // Said before another line is tried""")
    s = one(s, """            val exit = if (
                startTransport(candidate, upstream, requestedGeneration, setErrorOnFailure = false) && ensureBridge()
            ) {
                verifyTunnel()
            } else {""",
            """            val admission = startTransport(candidate, upstream, requestedGeneration, setErrorOnFailure = false)
            val exit = if (admission != null && ensureBridge()) {
                admittedExit(admission)
            } else {""")
    s = one(s, "        if (!startTransport(location, upstream, requestedGeneration, setErrorOnFailure = !retries)) {",
            """        val admission = startTransport(location, upstream, requestedGeneration, setErrorOnFailure = !retries)
        if (admission == null) {""")
    s = one(s, "            val proxyExit = verifyTunnel()", "            val proxyExit = admittedExit(admission)")
    s = one(s, """        val exit = verifyTunnel()
        if (requestedGeneration != generation) return
        if (exit == null) {
            failUnverifiedTunnel("VPN tunnel", retries, requestedGeneration)""",
            """        val exit = admittedExit(admission)
        if (requestedGeneration != generation) return
        if (exit == null) {
            failUnverifiedTunnel("VPN tunnel", retries, requestedGeneration)""")
    # All actual callers either consume a preverified result or probe exactly
    # once via the helper. No extra periodic callback, timer, route or task.
    assert s.count("startTransport(") == old.count("startTransport(") == 4
    assert s.count("admittedExit(admission)") == 4
    assert s.count("verifyTunnel()") == 3   # definition, reserve callback, helper
    assert s.count("scope.launch") == old.count("scope.launch")
    assert s.count("delay(") == old.count("delay(")
    p.write_text(s)
    print("OBHODUS_VERIFIED_RESERVE_SOURCE PASS")

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use <effective app>, assertions enabled")
    apply(Path(sys.argv[1]).resolve())
