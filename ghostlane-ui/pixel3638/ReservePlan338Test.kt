package org.olcbox.app.vpn

import org.olcbox.app.data.model.LocationConfig
import kotlinx.coroutines.test.runTest
import kotlin.test.*

class ReservePlan338Test {
    private val base = LocationConfig("test", "primary", "a".repeat(64), "mtslink", "vp8channel",
        failoverRoomIds = listOf("same-provider"))
    private val rooms = mapOf("ktalk" to "https://example.ktalk.ru/abc-12", "dion" to "https://dion.vc/event/test_room")
    @Test fun orderAndIsolation() {
        val plan = ReservePlan338.order(base, rooms, "auto", true)
        assertEquals(listOf("mtslink", "ktalk", "dion"), plan.map { it.bypassProvider })
        assertEquals(listOf("vp8channel", "datachannel", "vp8channel"), plan.map { it.transport })
        assertTrue(plan.all { it.key == base.key })
        assertTrue(plan.drop(1).all { it.failoverRoomIds.isEmpty() })
        assertSame(base, ReservePlan338.order(base, rooms, "auto", false).first())
        assertEquals(listOf(base), ReservePlan338.order(base, emptyMap(), "auto", true))
        assertEquals("dion", ReservePlan338.order(base, rooms, "dion", false).single().bypassProvider)
        assertEquals(listOf(base), ReservePlan338.order(base, rooms, "mtslink", true))
        val other = base.copy(bypassProvider = "jitsi")
        assertEquals(listOf(other), ReservePlan338.order(other, rooms, "auto", true))
    }
    @Test fun managerUriMatchesAccountAndCarrier341() {
        val room = rooms.getValue("ktalk")
        val key = base.key
        val prefix = "olcrtc://ktalk?datachannel@$room#"
        assertEquals(room, ReservePlan338.roomFromClipboard(prefix + key + "$" + "KTalk", key))
        assertEquals(room, ReservePlan338.roomFromClipboard(prefix + key.uppercase(), key))
        assertEquals(room, ReservePlan338.roomFromClipboard("$room/", key))
        assertNull(ReservePlan338.roomFromClipboard(prefix + "b".repeat(64), key))
        assertNull(ReservePlan338.roomFromClipboard(prefix.replace("datachannel", "vp8channel") + key, key))
        assertNull(ReservePlan338.roomFromClipboard(prefix.replace("ktalk?", "dion?") + key, key))
        assertNull(ReservePlan338.roomFromClipboard(prefix + key + "\nextra", key))
    }
    @Test fun invalidRooms() {
        for (invalid in listOf("https://a.ktalk.ru.evil/abc", "https://u@a.ktalk.ru/abc", "http://dion.vc/event/abc",
            "https://x.ktalk.ru/ab", "https://dion.vc/event/abc?token=x", "https://dion.vc/event/a/b", "olcrtc://bad")) {
            assertNull(ReservePlan338.provider(invalid))
        }
        assertEquals(listOf(base), ReservePlan338.order(base, mapOf("dion" to rooms.getValue("ktalk")), "auto", true))
    }
    @Test fun selectableModeMatchesAvailableRooms() {
        assertEquals("auto", ReservePlan338.availableMode(null, rooms))
        assertEquals("mtslink", ReservePlan338.availableMode("mtslink", rooms))
        assertEquals("ktalk", ReservePlan338.availableMode("ktalk", rooms))
        assertEquals("dion", ReservePlan338.availableMode("dion", rooms))
        assertEquals("auto", ReservePlan338.availableMode("ktalk", emptyMap()))
        assertEquals("auto", ReservePlan338.availableMode("dion", mapOf("dion" to rooms.getValue("ktalk"))))
        assertEquals("auto", ReservePlan338.availableMode("unknown", rooms))
    }
    @Test fun advanceOnceAndCancel() = runTest {
        val plan = ReservePlan338.order(base, rooms, "auto", true)
        val calls = mutableListOf<Boolean>()
        assertTrue(ReservePlan338.start(plan, { true }) { p, last -> calls += last; p.bypassProvider == "dion" })
        assertEquals(listOf(false, false, true), calls)
        calls.clear()
        assertFalse(ReservePlan338.start(plan, { true }) { _, last -> calls += last; false })
        assertEquals(listOf(false, false, true), calls)
        calls.clear()
        assertFalse(ReservePlan338.start(plan, { calls.isEmpty() }) { _, last -> calls += last; false })
        assertEquals(1, calls.size)
    }
}
