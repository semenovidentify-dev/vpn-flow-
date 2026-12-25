package org.olcbox.app.vpn

/** Explicit foreground click only. No work occurs except when existing caller drives events. */
internal enum class TypedDpiProbeResult { VerifiedBoundPlayback, ConfirmedLocalFailure, Indeterminate }
internal class TypedDpiProbeToken internal constructor(
    val wifiGeneration: Long,
    val candidate: TypedDpiCandidate,
    val ordinal: Int,
    val maxDurationMs: Long
)
internal data class TypedDpiProbeWinner(val candidate: TypedDpiCandidate, val elapsedMs: Long)

/**
 * The caller must keep old proven routing/configuration, hold one Wi-Fi-protected session
 * at a time, wait for teardown before calling next, and run no external probe after revoke.
 * The only output eligible for LKG installation is a winner from verified playback.
 */
internal class YoutubeTypedProbePlan(
    candidates: List<TypedDpiCandidate>,
    private val wifiGeneration: Long,
    startedElapsedMs: Long
) {
    companion object {
        const val MAX_CANDIDATES = 9
        const val TOTAL_BUDGET_MS = 60_000L
        const val STEP_BUDGET_MS = 6_000L
    }
    private val list = candidates.take(MAX_CANDIDATES).toList()
    private val deadline = startedElapsedMs + TOTAL_BUDGET_MS
    private var lastTime = startedElapsedMs
    private var nextIndex = 0
    private var active: TypedDpiProbeToken? = null
    private var finished = false
    private var revoked = false
    private var result: TypedDpiProbeWinner? = null
    init {
        require(wifiGeneration > 0L && startedElapsedMs in 0..Long.MAX_VALUE - TOTAL_BUDGET_MS)
    }
    fun next(currentGeneration: Long, nowElapsedMs: Long): TypedDpiProbeToken? {
        if (finished || active != null) return null
        if (currentGeneration != wifiGeneration || nowElapsedMs < lastTime ||
            nowElapsedMs >= deadline || nextIndex >= list.size) {
            if (currentGeneration != wifiGeneration || nowElapsedMs < lastTime) revoked = true
            finished = true
            return null
        }
        lastTime = nowElapsedMs
        val index = nextIndex++
        return TypedDpiProbeToken(wifiGeneration, list[index], index + 1,
            minOf(STEP_BUDGET_MS, deadline - nowElapsedMs)).also { active = it }
    }

    fun complete(token: TypedDpiProbeToken, currentGeneration: Long, nowElapsedMs: Long,
                 evidence: TypedDpiProbeResult, elapsedMs: Long): Boolean {
        if (finished || active !== token) return false
        if (currentGeneration != wifiGeneration || nowElapsedMs < lastTime) {
            revoke(); return false
        }
        active = null
        val wallDuration = nowElapsedMs - lastTime
        lastTime = nowElapsedMs
        if (nowElapsedMs >= deadline || wallDuration > token.maxDurationMs ||
            elapsedMs !in 0..wallDuration) {
            revoke()
            return false
        }
        if (evidence == TypedDpiProbeResult.Indeterminate) {
            // Wi-Fi loss, ambiguous timeout, user cancel, unrelated app issue: stop immediately.
            revoke()
            return false
        }
        if (evidence == TypedDpiProbeResult.VerifiedBoundPlayback) {
            val current = result
            if (current == null || elapsedMs < current.elapsedMs) {
                result = TypedDpiProbeWinner(token.candidate, elapsedMs)
            }
            // A genuinely verified playback that starts quickly is enough;
            // avoid launching additional strategies after a good result.
            if(elapsedMs<=2_500L) finished=true
        }
        if (nextIndex == list.size) finished = true
        return true
    }

    fun revoke() { revoked = true; active = null; finished = true; result = null }

    /** Caller only persists after explicit definitive local proof. No signed-pack type conversion. */
    fun winner(currentGeneration: Long): TypedDpiProbeWinner? =
        if (finished && !revoked && currentGeneration == wifiGeneration) result else null
}
