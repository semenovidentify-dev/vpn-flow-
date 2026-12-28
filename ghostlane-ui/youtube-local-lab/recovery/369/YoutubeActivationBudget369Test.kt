package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import java.util.concurrent.Executors
import java.util.concurrent.Callable

class YoutubeActivationBudget369Test {
    @Test fun hundredCallbacksOnlyOneRefreshAndRetry() {
        val budget=YoutubeActivationBudget369()
        val executor=Executors.newFixedThreadPool(8)
        try {
            assertEquals(1, executor.invokeAll(List(100){Callable{budget.claimRefresh()}}).count{it.get()})
            assertEquals(1, executor.invokeAll(List(100){Callable{budget.claimRetry()}}).count{it.get()})
        } finally {executor.shutdownNow()}
        budget.reset()
        assertTrue(budget.claimRefresh());assertFalse(budget.claimRefresh())
        assertTrue(budget.claimRetry());assertFalse(budget.claimRetry())
    }
    @Test fun cacheTimeAndCandidateLimits(){
        assertFalse(YoutubeActivationBudget369.fresh(100,null))
        assertFalse(YoutubeActivationBudget369.fresh(100,101))
        assertFalse(YoutubeActivationBudget369.fresh(21601,1))
        assertTrue(YoutubeActivationBudget369.fresh(21600,1))
        assertEquals(listOf(0),YoutubeActivationBudget369.automaticCandidates((0..8).toList()))
        assertEquals(emptyList<Int>(),YoutubeActivationBudget369.automaticCandidates(emptyList()))
    }
}
