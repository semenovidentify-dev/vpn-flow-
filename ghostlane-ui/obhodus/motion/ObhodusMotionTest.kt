package org.olcbox.app.ui.features.home

import kotlin.random.Random
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class ObhodusMotionTest {
    private val idle = ObhodusPhase.Disconnected
    private val connecting = ObhodusPhase.Connecting
    private val connected = ObhodusPhase.Connected
    private fun fresh() = ObhodusMotionSession(idle).also { it.observe(idle,true) }

    @Test fun noImmediateRepeatsAndAllFiveScenarios() {
        val seen = mutableSetOf<Int>()
        val r = Random(21)
        var last = -1
        val s = fresh()
        repeat(300) {
            val n = s.begin(last,r)
            assertNotEquals(last,n)
            assertEquals(n,s.begin(n,r)) // same outstanding attempt
            seen.add(n)
            s.cancel()
            last = n
        }
        assertEquals(setOf(0,1,2,3,4),seen)
        assertEquals(listOf("Barrier","Portal","Stamp","PixelSwipe","Error451"), ObhodusScenario.entries.map { it.name })
    }
    @Test fun eachNewScenarioWaitsForSuccessAndCanBeCancelled() {
        for (scenario in listOf(ObhodusScenario.PixelSwipe, ObhodusScenario.Error451)) {
            val random = Random(37)
            var found = false
            repeat(100) {
                val session = fresh()
                if (session.begin(-1, random) == scenario.ordinal) {
                    assertEquals(ObhodusMotionPlan(ObhodusMotionKind.Waiting, scenario), session.observe(connecting,true))
                    assertEquals(ObhodusMotionPlan(ObhodusMotionKind.Success, scenario), session.observe(connected,true))
                    assertEquals(ObhodusMotionKind.Static, session.observe(connected,true).kind)
                    val cancelled = fresh()
                    cancelled.begin(-1)
                    cancelled.observe(connecting,true)
                    cancelled.cancel()
                    assertEquals(ObhodusMotionKind.Static, cancelled.observe(connected,true).kind)
                    found = true
                }
            }
            assertTrue(found)
        }
    }
    @Test fun fastSuccessIsConsumedOnceAndInitialConnectedIsStatic() {
        val s = fresh()
        s.begin(-1)
        assertEquals(ObhodusMotionKind.Success,s.observe(connected,true).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(connected,true).kind)
        assertEquals(ObhodusMotionKind.Static,ObhodusMotionSession(connected).observe(connected,true).kind)
    }
    @Test fun waitingNeverClaimsSuccessAndFailureCancels() {
        val s = fresh()
        val n = s.begin(-1)
        repeat(10) {
            val wait = s.observe(connecting,true)
            assertEquals(ObhodusMotionKind.Waiting,wait.kind)
            assertEquals(n,wait.scenario?.ordinal)
        }
        assertEquals(ObhodusMotionKind.Failure,s.observe(ObhodusPhase.Failed,true).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(ObhodusPhase.Failed,true).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(connected,true).kind)
    }
    @Test fun failurePlaysOncePerAttemptAndNeverOnResume() {
        val s = fresh()
        repeat(3) {
            s.begin(-1)
            assertEquals(ObhodusMotionKind.Waiting, s.observe(connecting,true).kind)
            assertEquals(ObhodusMotionKind.Failure, s.observe(ObhodusPhase.Failed,true).kind)
            assertEquals(ObhodusMotionKind.Static, s.observe(ObhodusPhase.Failed,true).kind)
        }
        s.begin(-1)
        s.observe(connecting,true)
        s.observe(connecting,false)
        assertEquals(ObhodusMotionKind.Static,s.observe(ObhodusPhase.Failed,false).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(ObhodusPhase.Failed,true).kind)
        assertEquals(ObhodusMotionKind.Static,ObhodusMotionSession(ObhodusPhase.Failed).observe(ObhodusPhase.Failed,true).kind)
    }
    @Test fun hiddenAndCancelledAttemptsNeverReplaySuccess() {
        val s = fresh()
        s.begin(-1)
        s.observe(connecting,true)
        assertEquals(ObhodusMotionKind.Static,s.observe(connecting,false).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(connected,false).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(connected,true).kind)
        val c = fresh()
        c.begin(-1)
        c.observe(connecting,true)
        c.cancel()
        assertEquals(ObhodusMotionKind.Static,c.observe(connecting,true).kind)
        assertEquals(ObhodusMotionKind.Static,c.observe(connected,true).kind)
    }
    @Test fun resumeWaitingAndDisconnectAreBounded() {
        val s = fresh()
        s.begin(-1)
        s.observe(connecting,true)
        s.observe(connecting,false)
        assertEquals(ObhodusMotionKind.Waiting,s.observe(connecting,true).kind)
        assertEquals(ObhodusMotionKind.Success,s.observe(connected,true).kind)
        assertEquals(ObhodusMotionKind.Reverse,s.observe(ObhodusPhase.Stopping,true).kind)
        assertEquals(ObhodusMotionKind.Static,s.observe(idle,true).kind)
        assertEquals(listOf(920,1050,1100,1250,1250),ObhodusScenario.entries.map { it.finishMs })
        val p = floatArrayOf(0f,0f,100f,1f,200f,0f)
        assertEquals(0f,obhodusTrack(-5f,p))
        assertEquals(.5f,obhodusTrack(50f,p))
        assertEquals(1f,obhodusTrack(100f,p))
        assertEquals(0f,obhodusTrack(300f,p))
        assertTrue(obhodusEase(3f,0,10) in 0f..1f)
    }
}
