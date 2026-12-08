package org.olcbox.app.ui.features.home

import kotlin.random.Random

internal enum class ObhodusScenario(val loopMs: Int, val finishMs: Int) {
    Barrier(1600, 920), Portal(1600, 1050), Stamp(1200, 1100), PixelSwipe(1400, 1250), Error451(1600, 1250)
}
internal enum class ObhodusMotionKind { Static, Waiting, Success, Reverse, Failure }
internal data class ObhodusMotionPlan(
    val kind: ObhodusMotionKind, val scenario: ObhodusScenario? = null
)

// UI-thread-only, no network callbacks, no timers. The owner selects before
// invoking the existing connection callback. A success is consumed exactly once.
internal class ObhodusMotionSession(initial: ObhodusPhase) {
    private var previous = initial
    private var wasVisible = false
    private var selected: ObhodusScenario? = null
    fun begin(last: Int, random: Random = Random.Default): Int {
        selected?.let { return it.ordinal }
        val count = ObhodusScenario.entries.size
        val pick = if (last in 0 until count) {
            val n = random.nextInt(count - 1)
            if (n >= last) n + 1 else n
        } else random.nextInt(count)
        selected = ObhodusScenario.entries[pick]
        return pick
    }
    fun cancel() { selected = null }
    fun observe(phase: ObhodusPhase, visible: Boolean): ObhodusMotionPlan {
        val old = previous
        val continuouslyVisible = wasVisible && visible
        previous = phase
        wasVisible = visible
        val scenario = selected
        if (phase == ObhodusPhase.Connected) {
            selected = null
            return if (scenario != null && old != ObhodusPhase.Connected && continuouslyVisible)
                ObhodusMotionPlan(ObhodusMotionKind.Success, scenario)
            else ObhodusMotionPlan(ObhodusMotionKind.Static)
        }
        if (phase == ObhodusPhase.Stopping || phase == ObhodusPhase.Reconnecting ||
            ((phase == ObhodusPhase.Disconnected || phase == ObhodusPhase.Failed) && old != phase)) {
            selected = null
        }
        if (!visible) return ObhodusMotionPlan(ObhodusMotionKind.Static)
        if (phase == ObhodusPhase.Failed && old != phase && continuouslyVisible &&
            (scenario != null || old == ObhodusPhase.Connecting || old == ObhodusPhase.Reconnecting))
            return ObhodusMotionPlan(ObhodusMotionKind.Failure, ObhodusScenario.Barrier)
        if (phase == ObhodusPhase.Connecting && selected != null)
            return ObhodusMotionPlan(ObhodusMotionKind.Waiting, selected)
        if (continuouslyVisible && old == ObhodusPhase.Connected &&
            (phase == ObhodusPhase.Stopping || phase == ObhodusPhase.Disconnected))
            return ObhodusMotionPlan(ObhodusMotionKind.Reverse, ObhodusScenario.Barrier)
        return ObhodusMotionPlan(ObhodusMotionKind.Static)
    }
}

internal fun obhodusEase(t: Float, start: Int, end: Int): Float {
    val p = ((t - start) / (end - start)).coerceIn(0f, 1f)
    return p * p * (3f - 2f * p)
}
internal fun obhodusTrack(t: Float, points: FloatArray): Float {
    if (t <= points[0]) return points[1]
    var i = 2
    while (i < points.size) {
        if (t <= points[i]) {
            val k = ((t - points[i-2]) / (points[i] - points[i-2])).coerceIn(0f, 1f)
            return points[i-1] + (points[i+1] - points[i-1]) * k * k * (3f - 2f*k)
        }
        i += 2
    }
    return points.last()
}
