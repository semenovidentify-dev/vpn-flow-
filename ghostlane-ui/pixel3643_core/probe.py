#!/usr/bin/env python3
"""Reproduce the ready-with-no-traffic gap in *actual* expanded service method.

Compile the exact original/patched startTransport and exact ReservePlan338
over pure test doubles. Full app compilation/real Android network separate.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from prepare_verified_reserve import SERVICE, apply

HERE = Path(__file__).resolve().parent
PLANNER = "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/ReservePlan338.kt"

MODEL = """package org.olcbox.app.data.model
import org.olcbox.app.net.LocationKind
data class LocationConfig(
    val name: String = "",
    val id: String = "",
    val key: String = "",
    val bypassProvider: String = "mtslink",
    val transport: String = "vp8channel",
    val kind: LocationKind = LocationKind.Olcrtc,
    val failoverRoomIds: List<String> = emptyList()
) {
    fun isComplete() = id.isNotBlank() && key.isNotBlank()
    fun normalized() = this
}
"""
KIND = """package org.olcbox.app.net
enum class LocationKind { Olcrtc, Other }
"""
SETTINGS = """package org.olcbox.app.vpn
import org.olcbox.app.data.model.LocationConfig
import org.olcbox.app.vpn.service.TestService
internal class ReserveSettings338(private val service: TestService, location: LocationConfig) {
    val mode get() = service.mode
    fun rooms() = service.rooms
}
"""
FIXTURE = r"""package org.olcbox.app.vpn.service
import kotlin.coroutines.coroutineContext
import kotlinx.coroutines.*
import org.olcbox.app.data.model.LocationConfig
import android.util.Log

internal class Network
internal class NetworkCapabilities {
    fun hasTransport(value: Int) = true
    companion object { const val TRANSPORT_CELLULAR = 0 }
}
internal class ConnectivityManager {
    fun getNetworkCapabilities(network: Network): NetworkCapabilities? = NetworkCapabilities()
}
internal object OlcboxVpnState {
    var activeLocation: LocationConfig? = null
}
internal data class TunnelExit(val name: String)
internal class TestService {
    val base = LocationConfig("test", "primary", "a".repeat(64), "mtslink", "vp8channel")
    val rooms = mutableMapOf("ktalk" to "https://example.ktalk.ru/test-room")
    var mode = "auto"
    var generation = 1L
    val connectivityManager = ConnectivityManager()
    val events = mutableListOf<String>()
    val ready = mutableMapOf("mtslink" to true, "ktalk" to true)
    val carrying = mutableMapOf("mtslink" to false, "ktalk" to true)
    var invalidateOnVerify: String? = null
    var invalidateOnStart: String? = null
    var invalidateOnStop = false
    var stoppedBeforeOuter = false
    inner class FakeEngine {
        var active: String? = null
        suspend fun start(location: LocationConfig, upstream: Network, attempt: Long, error: Boolean): Boolean {
            val p = location.bypassProvider
            events += "start:$p"
            active = p.takeIf { ready[it] == true }
            if (invalidateOnStart == p) generation++
            return active != null
        }
    }
    val engine = FakeEngine()
    fun addLog(line: String) = Unit
    suspend fun verifyTunnel(): TunnelExit? {
        val p = engine.active ?: "none"
        events += "verify:$p"
        if (invalidateOnVerify == p) generation++
        return if (carrying[p] == true) TunnelExit(p) else null
    }
    fun logUnverifiedTunnel(line: String) { events += "no-traffic:" + engine.active }
    suspend fun stopMobileAndWait() {
        events += "stop:" + engine.active
        engine.active = null
        if (invalidateOnStop) generation++
    }
    fun unbindProcessFromNetwork() { events += "unbind" }
    fun isActiveTransportRunning() = engine.active != null && !stoppedBeforeOuter
    // EXACT_METHODS

    suspend fun connect(): TunnelExit? {
        val originalGeneration = generation
        val admission = startTransport(base, Network(), originalGeneration, true)
        // OUTER_VERIFIER
    }
}
private fun checkEvents(service: TestService, vararg expected: String) {
    check(service.events == expected.toList()) { "expected=${expected.toList()}, actual=${service.events}" }
}
fun main() = runBlocking {
    // CASES
}
"""
BEFORE = """val s = TestService()
    check(s.connect() == null)
    checkEvents(s, "start:mtslink", "verify:mtslink")
    println("OBHODUS_READY_WITHOUT_TRAFFIC_BEFORE_REPRODUCED")"""
AFTER = """run {
        val s = TestService()
        check(s.connect() == TunnelExit("ktalk"))
        checkEvents(s, "start:mtslink", "verify:mtslink", "no-traffic:mtslink", "stop:mtslink", "unbind",
            "start:ktalk", "verify:ktalk")
    }
    run {
        val s = TestService()
        s.carrying["mtslink"] = true
        check(s.connect() == TunnelExit("mtslink"))
        checkEvents(s, "start:mtslink", "verify:mtslink")
    }
    run {
        val s = TestService()
        s.ready["mtslink"] = false
        check(s.connect() == TunnelExit("ktalk"))
        checkEvents(s, "start:mtslink", "start:ktalk", "verify:ktalk")
    }
    run {
        val s = TestService()
        s.mode = "mtslink"
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink")
    }
    run {
        val s = TestService()
        s.mode = "ktalk"
        check(s.connect() == TunnelExit("ktalk"))
        checkEvents(s, "start:ktalk", "verify:ktalk")
    }
    run {
        val s = TestService()
        s.rooms.clear()
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink")
    }
    run {
        val s = TestService()
        s.carrying["ktalk"] = false
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink", "no-traffic:mtslink", "stop:mtslink", "unbind",
            "start:ktalk", "verify:ktalk")
    }
    run {
        val s = TestService()
        s.invalidateOnVerify = "mtslink"
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink")
    }
    run {
        val s = TestService()
        s.invalidateOnStart = "mtslink"
        check(s.connect() == null)
        checkEvents(s, "start:mtslink")
    }
    run {
        val s = TestService()
        s.invalidateOnStop = true
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink", "no-traffic:mtslink", "stop:mtslink")
    }
    run {
        val s = TestService()
        s.carrying["mtslink"] = true
        s.stoppedBeforeOuter = true
        check(s.connect() == null)
        checkEvents(s, "start:mtslink", "verify:mtslink")
    }
    println("OBHODUS_VERIFIED_RESERVE_11_CASES PASS")"""

def run(root, updated):
    text = (root / SERVICE).read_text()
    start = text.index("    private suspend fun startTransport(")
    end = text.index("\n    /**\n     * A loopback port", start)
    methods = text[start:end]
    verify = ("return if (generation == originalGeneration && admission != null) admittedExit(admission) else null" if updated
              else "return if (generation == originalGeneration && admission) verifyTunnel() else null")
    code = (FIXTURE.replace("// EXACT_METHODS", methods)
            .replace("// OUTER_VERIFIER", verify).replace("// CASES", AFTER if updated else BEFORE))
    kotlin = Path(shutil.which("kotlinc")).resolve()
    cor = kotlin.parents[1] / "lib/kotlinx-coroutines-core-jvm.jar"
    assert cor.is_file(), cor
    with tempfile.TemporaryDirectory() as work:
        d = Path(work)
        for name, value in [("Model.kt", MODEL), ("Kind.kt", KIND), ("Settings.kt", SETTINGS), ("Test.kt", code),
                            ("Clock.kt", "package android.os\nobject SystemClock { fun elapsedRealtime() = 0L }"),
                            ("Log.kt", "package android.util\nobject Log { fun i(tag: String, line: String) = 0 }")]:
            (d / name).write_text(value)
        jar = d / "test.jar"
        subprocess.run(["kotlinc", "-cp", str(cor), *map(str,d.glob("*.kt")),
                        str(root / PLANNER), "-include-runtime", "-d", str(jar)], check=True)
        subprocess.run(["java", "-cp", f"{jar}:{cor}", "org.olcbox.app.vpn.service.TestKt"], check=True)

if __name__ == "__main__":
    assert len(sys.argv) == 2 and not sys.flags.optimize
    root = Path(sys.argv[1]).resolve()
    run(root, False)
    apply(root)
    run(root, True)
