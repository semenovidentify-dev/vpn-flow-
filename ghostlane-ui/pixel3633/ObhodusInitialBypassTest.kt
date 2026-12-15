package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.test.assertFalse

class ObhodusInitialBypassTest {
    @Test fun initialBypassOnlyExactInstalledPackages() {
        val installed = setOf("ru.oneme.app", "ru.yandex.uber", "ru.rostel",
            "com.wildberries.ru", "ru.ozon.app.android", "com.idamob.tinkoff.android",
            "com.android.chrome", "com.google.android.youtube", "ru.sberbankmobile",
            "ru.yandex.uber.fake", "com.fasten.rider")
        assertEquals(setOf("ru.oneme.app", "ru.yandex.uber", "ru.rostel",
            "com.wildberries.ru", "ru.ozon.app.android", "com.idamob.tinkoff.android"),
            initialBypassPackages(true, true, installed))
    }

    @Test fun initialBypassPreservesUpdatesAndSavedEmptyLists() {
        val installed = ObhodusInitialBypassPackages
        assertTrue(initialBypassPackages(false, true, installed).isEmpty())
        assertTrue(initialBypassPackages(true, false, installed).isEmpty())
        assertTrue(initialBypassPackages(false, false, installed).isEmpty())
    }

    @Test fun initialBypassMissingAppsDoesNotCreateExclusions() {
        assertTrue(initialBypassPackages(true, true, emptySet()).isEmpty())
        assertTrue(initialBypassPackages(true, true, setOf("org.example.app")).isEmpty())
    }

    @Test fun initialBypassReviewedListHasTwelvePackages() {
        assertEquals(12, ObhodusInitialBypassPackages.size)
        assertFalse("ru.sberbankmobile" in ObhodusInitialBypassPackages)
        assertTrue("com.idamob.tinkoff.android" in ObhodusInitialBypassPackages)
        assertEquals(ObhodusInitialBypassPackages,
            initialBypassPackages(true, true, ObhodusInitialBypassPackages))
    }
}
