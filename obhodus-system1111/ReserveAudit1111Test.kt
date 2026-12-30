package org.olcbox.app.vpn

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.olcbox.app.data.model.LocationConfig
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse

/** Exercise the real two-provider selector. No network, accounts or Android service. */
class ReserveAudit1111Test {
    private val base = LocationConfig("test", "primary", "a".repeat(64), "mtslink", "vp8channel")
    private val rooms = mapOf("ktalk" to "https://example.ktalk.ru/lab")
    private val planner = ReservePlan338

    @Test fun explicitChoiceAndHealthyAutoNeverTouchTheOtherRoom() = runTest {
        var cases = 0
        for (mobile in listOf(false, true)) for (mode in listOf("auto", "mtslink", "ktalk")) {
            for (mts in listOf(false, true)) for (talk in listOf(false, true)) {
                val calls = mutableListOf<Pair<String, Boolean>>()
                val plan = planner.order(base, rooms, mode, mobile)
                val result = planner.start(plan, { true }) { p, last ->
                    calls += p.bypassProvider to last
                    assertEquals(base.key, p.key)
                    if (p.bypassProvider == "mtslink") mts else talk
                }
                val primary = "mtslink" to (mode != "auto")
                val backup = "ktalk" to true
                val expected = when {
                    mode == "ktalk" -> listOf(backup)
                    mode == "mtslink" || mts -> listOf(primary)
                    else -> listOf(primary, backup)
                }
                assertEquals(expected, calls)
                assertEquals(when (mode) { "mtslink" -> mts; "ktalk" -> talk; else -> mts || talk }, result)
                cases++
            }
        }
        assertEquals(24, cases)
    }

    @Test fun generationChangeWhileWaitingNeverPublishesOrAdvances() = runTest {
        for (waitingOn in listOf("mtslink", "ktalk")) for (reported in listOf(false, true)) {
            var epoch = 1
            val begin = CompletableDeferred<Unit>()
            val response = CompletableDeferred<Boolean>()
            val calls = mutableListOf<String>()
            val result = async {
                planner.start(planner.order(base, rooms, "auto", true), { epoch == 1 }) { p, _ ->
                    calls += p.bypassProvider
                    if (p.bypassProvider == waitingOn) {
                        begin.complete(Unit)
                        response.await()
                    } else false
                }
            }
            begin.await()
            epoch++
            response.complete(reported)
            assertFalse(result.await())
            assertEquals(if (waitingOn == "mtslink") listOf("mtslink") else listOf("mtslink", "ktalk"), calls)
        }
    }
}
