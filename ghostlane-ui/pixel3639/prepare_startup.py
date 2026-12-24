#!/usr/bin/env python3
"""339: bounded KTalk readiness budget and non-secret diagnostic stages.
Apply only after the verified 338 application overlays.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
def one(rel, old, new):
    p = root / rel
    source = p.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"339 source anchor changed: {rel}: {old[:80]}")
    p.write_text(source.replace(old, new, 1))

common = "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/olc/RustCarriers.kt"
test = "sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/olc/RustCarriersTest.kt"
engine = "androidApp/src/rustcore/kotlin/org/olcbox/app/rustcore/RustCoreEngine.kt"

one(common, "object RustCarriers {\n", """object RustCarriers {
    // KTalk's guest issue, XMPP join, ICE gather and channel-open phases use
    // separate bounded native waits. A single 35 s outer deadline could stop
    // one before its own deadline. Keep every other carrier's existing budget.
    fun startupTimeoutMs(provider: String, defaultMs: Long): Long =
        if (LocationConfig.normalizeProvider(provider) == LocationConfig.PROVIDER_KTALK)
            maxOf(defaultMs, 90_000L) else defaultMs
""")
one(test, "class RustCarriersTest {\n", """class RustCarriersTest {
    @Test
    fun ktalkStartupBudgetDoesNotChangeOtherCarriers() {
        assertEquals(90_000L, RustCarriers.startupTimeoutMs("ktalk", 35_000L))
        assertEquals(90_000L, RustCarriers.startupTimeoutMs(" KTALK ", 35_000L))
        for (provider in RustCarriers.carriedProviders - LocationConfig.PROVIDER_KTALK) {
            assertEquals(35_000L, RustCarriers.startupTimeoutMs(provider, 35_000L), provider)
        }
    }
""")
one(engine,
    """        try {
            rt.start()
            rt.waitReady(RustOlcParams.READY_TIMEOUT_MS)
        } catch (e: Exception) {
            // A half-started engine would hold the SOCKS port against the next attempt.""",
    """        val readyBudget = RustCarriers.startupTimeoutMs(testCarrier ?: params.provider, RustOlcParams.READY_TIMEOUT_MS)
        val extended = readyBudget > RustOlcParams.READY_TIMEOUT_MS
        val readyStartedAt = android.os.SystemClock.elapsedRealtime()
        if (extended) log("ktalk: readiness budget ms=$readyBudget")
        try {
            rt.start()
            rt.waitReady(readyBudget)
            if (extended) log("ktalk: ready elapsed ms=${android.os.SystemClock.elapsedRealtime() - readyStartedAt}")
        } catch (e: Exception) {
            if (extended) log("ktalk: readiness failed elapsed ms=${android.os.SystemClock.elapsedRealtime() - readyStartedAt}")
            // A half-started engine would hold the SOCKS port against the next attempt.""")
print("OBHODUS_339_STARTUP_SOURCE PASS")
