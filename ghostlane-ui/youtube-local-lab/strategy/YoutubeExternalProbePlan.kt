package org.olcbox.app.vpn

/** Explicit foreground click only. No work occurs except when existing caller drives events. */
internal enum class ExternalProbeResult { VerifiedBoundPlayback, ConfirmedLocalFailure, Indeterminate }
internal class ExternalProbeToken internal constructor(
    val wifiGeneration: Long,
    val candidate: ExternalStrategyCandidate,
    val ordinal: Int,
    val maxDurationMs: Long
)
internal data class ExternalProbeWinner(val candidate: ExternalStrategyCandidate, val elapsedMs: Long)

/**
 * The caller must keep old proven routing/configuration, hold one Wi-Fi-protected session
 * at a time, wait for teardown before calling next, and run no external probe after revoke.
 * The only output eligible for LKG installation is a winner from verified playback.
 */
internal class YoutubeExternalProbePlan(
    candidates: List<ExternalStrategyCandidate>,
    private val wifiGeneration: Long,
    startedElapsedMs: Long
) {
    private val list = candidates.take(4).toList()
    private val deadline = startedElapsedMs + 30_000L
    private var lastTime = startedElapsedMs
    private var nextIndex = 0
    private var active: ExternalProbeToken? = null
    private var finished = false
    private var revoked = false
    private var result: ExternalProbeWinner? = null
    init {
        require(wifiGeneration > 0L && startedElapsedMs in 0..Long.MAX_VALUE - 30_000L)
    }
    fun next(currentGeneration: Long, nowElapsedMs: Long): ExternalProbeToken? {
        if (finished || active != null) return null
        if (currentGeneration != wifiGeneration || nowElapsedMs < lastTime ||
            nowElapsedMs >= deadline || nextIndex >= list.size) {
            if (currentGeneration != wifiGeneration || nowElapsedMs < lastTime) revoked = true
            finished = true
            return null
        }
        lastTime = nowElapsedMs
        val index = nextIndex++
        return ExternalProbeToken(wifiGeneration, list[index], index + 1,
            minOf(6_000L, deadline - nowElapsedMs)).also { active = it }
    }

    fun complete(token: ExternalProbeToken, currentGeneration: Long, nowElapsedMs: Long,
                 evidence: ExternalProbeResult, elapsedMs: Long): Boolean {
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
        if (evidence == ExternalProbeResult.Indeterminate) {
            // Wi-Fi loss, ambiguous timeout, user cancel, unrelated app issue: stop immediately.
            revoke()
            return false
        }
        if (evidence == ExternalProbeResult.VerifiedBoundPlayback) {
            val current = result
            if (current == null || elapsedMs < current.elapsedMs) {
                result = ExternalProbeWinner(token.candidate, elapsedMs)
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
    fun winner(currentGeneration: Long): ExternalProbeWinner? =
        if (finished && !revoked && currentGeneration == wifiGeneration) result else null
}
