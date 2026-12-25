package org.olcbox.app.vpn

/** Local unsigned external provenance and playback proof. Never convert to VerifiedYoutubePack. */
internal data class TypedWorkingCandidate(
    val origin: ExternalStrategyOrigin,
    val row: Int,
    val program: TypedDpiProgram,
    val verifiedEpochSeconds: Long
)
internal data class TypedNetworkHistory(
    val current: TypedWorkingCandidate,
    val previous: TypedWorkingCandidate?
)
internal data class TypedStoreSnapshot(
    val highWater: ExternalStrategyOrigin?,
    val lastCheckedEpochSeconds: Long?,
    val networks: Map<String, TypedNetworkHistory>
)
internal class TypedWifiStoreToken internal constructor(
    val generation: Long,
    val networkKey: String?
)

internal class YoutubeTypedStore private constructor(
    private val backend: ExternalStoreBackend,
    private var state: TypedStoreSnapshot,
    private var blocked: Boolean,
    private var legacyMigrationPending: Boolean = false,
    private var expectedRecord: ByteArray? = null
) {
    private var active: TypedWifiStoreToken? = null
    private var activePlan: YoutubeTypedProbePlan? = null

    /** Do not reset a corrupted stored high-water; caller can still use the built-in strategy. */
    fun isBlocked() = blocked
    fun snapshot() = state.copy(networks = state.networks.toMap())

    /** Record observed stable provenance on a manual check, even when zero candidates are compatible. */
    fun observe(update: TypedDpiImport, checkedEpochSeconds: Long): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!TypedStoreRules.validOrigin(update.origin) ||
            !TypedStoreRules.validEpoch(checkedEpochSeconds)) return ExternalStoreResult.Rejected
        val old = state.highWater
        if (old != null && (update.origin.version < old.version ||
                (update.origin.version == old.version && update.origin != old))) {
            return ExternalStoreResult.Rejected
        }
        // Avoid needless flash writes if the same completed check is replayed.
        val next = state.copy(highWater = update.origin, lastCheckedEpochSeconds =
            maxOf(state.lastCheckedEpochSeconds ?: checkedEpochSeconds, checkedEpochSeconds))
        if (next == state && !legacyMigrationPending) return unchanged()
        val result = save(next)
        if (result == ExternalStoreResult.Saved && old != update.origin) revoke()
        return result
    }

    /** Called only for a currently validated physical Wi-Fi via the existing coordinator. */
    fun begin(generation: Long, opaqueNetworkKey: String?): TypedWifiStoreToken {
        require(generation > 0L)
        val token = TypedWifiStoreToken(generation, opaqueNetworkKey?.takeIf(TypedStoreRules::validKey))
        revoke()
        active = token
        return token
    }
    fun revoke() {
        activePlan?.revoke()
        activePlan = null
        active = null
    }

    /** Create the one plan associated by identity with this store's active Wi-Fi token. */
    fun startProbe(token: TypedWifiStoreToken, currentGeneration: Long,
                   update: TypedDpiImport, startedElapsedMs: Long): YoutubeTypedProbePlan? {
        if (blocked || !validSession(token, currentGeneration) || token.networkKey == null ||
            update.origin != state.highWater || activePlan != null || update.candidates.isEmpty() ||
            update.candidates.size > YoutubeExternalStrategySource.MAX_ROWS ||
            update.candidates.any { it.origin != update.origin || !TypedStoreRules.validCandidate(it) })
            return null
        if (startedElapsedMs !in 0..Long.MAX_VALUE - YoutubeTypedProbePlan.TOTAL_BUDGET_MS) return null
        return YoutubeTypedProbePlan(update.candidates, currentGeneration, startedElapsedMs).also {
            activePlan = it
        }
    }

    /** Built-in is selected by caller when null. No cross-network application of guessed strategies. */
    fun lastWorking(token: TypedWifiStoreToken, currentGeneration: Long): TypedWorkingCandidate? {
        if (blocked || !validSession(token, currentGeneration)) return null
        val network = token.networkKey ?: return null
        return state.networks[network]?.current
    }

    /**
     * Requires proven local playback from the exact active probe plan/wifi generation.
     * Caller does not supply an unattested winner object or source/command data.
     */
    fun promote(token: TypedWifiStoreToken, currentGeneration: Long,
                plan: YoutubeTypedProbePlan, verifiedEpochSeconds: Long): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!validSession(token, currentGeneration) || activePlan !== plan || !TypedStoreRules.validEpoch(verifiedEpochSeconds))
            return ExternalStoreResult.Rejected
        val network = token.networkKey ?: return ExternalStoreResult.Rejected
        val winner = plan.winner(currentGeneration) ?: return ExternalStoreResult.Rejected
        val candidate = winner.candidate
        if (candidate.origin != state.highWater || !TypedStoreRules.validCandidate(candidate))
            return ExternalStoreResult.Rejected
        // Consume token: a failed disk write cannot silently retry with stale playback evidence.
        revoke()
        val current = TypedWorkingCandidate(candidate.origin, candidate.row, candidate.program,
            verifiedEpochSeconds)
        val old = state.networks[network]
        if (old != null && TypedStoreRules.sameIdentity(old.current, current))
            return unchanged()
        val entries = LinkedHashMap(state.networks)
        entries.remove(network)
        entries[network] = TypedNetworkHistory(current, old?.current)
        while (entries.size > TypedStoreRules.MAX_NETWORKS) entries.remove(entries.keys.first())
        return save(state.copy(networks = entries.toMap()))
    }

    /**
     * Call ONLY after confirmed local strategy failure, never network loss/ordinary timeout.
     * Explicit failure identity and generation fence prevent stale rollback of a newer LKG.
     */
    fun rollback(token: TypedWifiStoreToken, currentGeneration: Long,
                 confirmedFailed: TypedWorkingCandidate): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!validSession(token, currentGeneration)) return ExternalStoreResult.Rejected
        val network = token.networkKey ?: return ExternalStoreResult.Rejected
        val history = state.networks[network] ?: return unchanged()
        if (history.current != confirmedFailed) return ExternalStoreResult.Rejected
        revoke()
        val next = LinkedHashMap(state.networks)
        if (history.previous == null) next.remove(network)
        else next[network] = TypedNetworkHistory(history.previous, null)
        // Do not lower source high-water; rolled-back candidates cannot be promoted from stale tags.
        return save(state.copy(networks = next.toMap()))
    }

    private fun validSession(token: TypedWifiStoreToken, generation: Long) =
        active === token && token.generation == generation

    private fun stale(): ExternalStoreResult {
        blocked=true
        revoke()
        return ExternalStoreResult.Rejected
    }

    private fun unchanged(): ExternalStoreResult = try {
        if(sameExternalRecord(backend.read(),expectedRecord))ExternalStoreResult.NoChange else stale()
    } catch(_:Exception){ ExternalStoreResult.WriteFailed }

    private fun save(next: TypedStoreSnapshot): ExternalStoreResult = try {
        val bytes = TypedStoreCodec.encode(next)
        if(!backend.compareAndWrite(expectedRecord,bytes))stale()
        else {
            expectedRecord=bytes
            state = next
            legacyMigrationPending = false
            ExternalStoreResult.Saved
        }
    } catch (_: ExternalCommitUncertain) {
        // Replacement may have succeeded but durability is unknown. Don't pretend old state
        // survived; disable further external use until a clean reload/repair.
        blocked = true
        revoke()
        ExternalStoreResult.Uncertain
    } catch (_: Exception) {
        ExternalStoreResult.WriteFailed
    }

    companion object {
        private fun initial() = TypedStoreSnapshot(null, null, emptyMap())
        fun open(backend: ExternalStoreBackend): YoutubeTypedStore = try {
            val raw = backend.read()
            if (raw == null) YoutubeTypedStore(backend, initial(), false)
            else {
                val restored = TypedStoreCodec.decode(raw)
                if (restored != null) YoutubeTypedStore(backend, restored, false, expectedRecord=raw)
                else {
                    val legacy = ExternalStoreCodec.decode(raw)
                    // Stage1 proof had no UDP. Retain origin/high-water but do NOT carry working
                    // playback proof into the changed native capability. Fall back to built-in
                    // until a new explicit protected stage3 playback test.
                    if (legacy != null) YoutubeTypedStore(backend,
                        TypedStoreSnapshot(legacy.highWater, legacy.lastCheckedEpochSeconds, emptyMap()),
                        false, legacyMigrationPending = true, expectedRecord=raw)
                    else YoutubeTypedStore(backend, initial(), true)
                }
            }
        } catch (_: Exception) {
            YoutubeTypedStore(backend, initial(), true)
        }
    }
}

internal object TypedStoreRules {
    const val MAX_NETWORKS = ExternalStoreRules.MAX_NETWORKS
    fun validKey(value: String) = ExternalStoreRules.validKey(value)
    fun validEpoch(value: Long) = ExternalStoreRules.validEpoch(value)
    fun validOrigin(origin: ExternalStrategyOrigin) = ExternalStoreRules.validOrigin(origin)
    fun validCandidate(candidate: TypedDpiCandidate) = validOrigin(candidate.origin) &&
        candidate.row in 1..YoutubeExternalStrategySource.MAX_ROWS &&
        TypedDpiProgram.fromNative(candidate.program.nativeTriples(), candidate.program.udpFake) == candidate.program
    fun validWorking(candidate: TypedWorkingCandidate) =
        validCandidate(TypedDpiCandidate(candidate.origin, candidate.row, candidate.program)) &&
            validEpoch(candidate.verifiedEpochSeconds)
    fun sameIdentity(first: TypedWorkingCandidate, second: TypedWorkingCandidate) =
        first.origin == second.origin && first.row == second.row && first.program == second.program
}
