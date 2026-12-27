package org.olcbox.app.vpn

import kotlin.test.*

class UpdateSlot368Test {
    @Test fun onlyLiveOwnerCanAcceptTheGesture() {
        val slot = UpdateSlot368()
        val a = Any()
        val b = Any()
        var calls = 0
        assertFalse(slot.request())
        slot.attach(a) { error("old owner") }
        slot.attach(b) { ++calls == 1 }
        slot.detach(a)
        assertTrue(slot.request())
        assertFalse(slot.request())
        slot.detach(b)
        assertFalse(slot.request())
        assertEquals(2, calls)
    }
}
