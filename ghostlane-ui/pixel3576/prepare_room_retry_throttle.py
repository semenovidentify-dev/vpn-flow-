#!/usr/bin/env python3
"""313 source-only: keep the refresh throttle intact on concurrent retries."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
for name, old, new in [
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeper.kt", "data class Refresh(val reason: String, val force: Boolean = false) : Event", "data class Refresh(val reason: String) : Event"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeper.kt", "            is Event.Refresh -> {\n                if (e.force) lastRefreshAt = null\n                refresh(e.reason)\n            }", "            // A retry is still subject to the same minimum refresh interval.\n            // Never clear the admission timestamp while another fetch is active.\n            is Event.Refresh -> refresh(e.reason)"),
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeper.kt", "events.trySend(Event.Refresh(\"retry\", force = true))", "events.trySend(Event.Refresh(\"retry\"))"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeperTest.kt", "        var cancelFromInside = false\n        var clock: () -> Long = { 0 }", "        var cancelFromInside = false\n        var fetchDelayMs = 0L\n        var clock: () -> Long = { 0 }"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeperTest.kt", "            fetchedAt += clock()\n            if (cancelFromInside) {", "            fetchedAt += clock()\n            if (fetchDelayMs > 0) kotlinx.coroutines.delay(fetchDelayMs)\n            if (cancelFromInside) {"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeperTest.kt", "    @Test fun pixel3574RepeatedFailuresBackOffForSixHours() = runTest {", "    @Test fun pixel3576RetryDuringFetchDoesNotEraseThrottle() = runTest {\n        val (k, io) = keeper(RoomFetchOutcome.Failed(503, null), ok(\"V7\"), ok(\"V8\"), firstSession = true)\n        k.onSessionOpened(\"V1\"); runCurrent()\n        advanceTimeBy(20_000L); io.fetchDelayMs = 12_000L\n        k.refreshNow(\"manual\"); runCurrent()\n        // Retry at 30s meets a fetch already in progress; it must not clear lastRefreshAt.\n        advanceTimeBy(13_000L); runCurrent()\n        io.fetchDelayMs = 0L\n        k.refreshNow(\"manual\"); runCurrent()\n        assertEquals(listOf(0L, 20_000L), io.fetchedAt)\n        advanceTimeBy(2_000L); k.refreshNow(\"manual\"); runCurrent()\n        assertEquals(listOf(0L, 20_000L, 35_000L), io.fetchedAt)\n        assertEquals(OlcrtcRoomList.Parsed(\"V8\", emptyList()), k.rooms)\n    }\n\n    @Test fun pixel3574RepeatedFailuresBackOffForSixHours() = runTest {"),
]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3576 anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_313_ROOM_RETRY_SCOPE", p.relative_to(root))
print("OBHODUS_313_ROOM_RETRY PASS")
