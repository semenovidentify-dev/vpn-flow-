package org.olcbox.app.vpn

/** Local unsigned external provenance and playback proof. Never convert to VerifiedYoutubePack. */
internal data class ExternalWorkingCandidate(
    val origin: ExternalStrategyOrigin,
    val row: Int,
    val tlsSplitBytes: Int,
    val verifiedEpochSeconds: Long
)
internal data class ExternalNetworkHistory(
    val current: ExternalWorkingCandidate,
    val previous: ExternalWorkingCandidate?
)
internal data class ExternalStoreSnapshot(
    val highWater: ExternalStrategyOrigin?,
    val lastCheckedEpochSeconds: Long?,
    val networks: Map<String, ExternalNetworkHistory>
)
internal enum class ExternalStoreResult { Saved, NoChange, Rejected, WriteFailed, Uncertain, Blocked }

/** A storage instance is owned by the existing serialized service coordinator; no background tasks. */
internal interface ExternalStoreBackend {
    fun read(): ByteArray?
    /** Throw before replacement on ordinary failure; throw ExternalCommitUncertain after replacement. */
    fun write(bytes: ByteArray)
    /** A store opened before another commit must never replace a newer snapshot. */
    fun compareAndWrite(expected: ByteArray?, bytes: ByteArray): Boolean = synchronized(this) {
        if (!sameExternalRecord(read(), expected)) false else { write(bytes); true }
    }
}
internal fun sameExternalRecord(a: ByteArray?, b: ByteArray?): Boolean =
    if(a==null || b==null) a==null && b==null else a.contentEquals(b)

internal class ExternalCommitUncertain(cause: Throwable) : Exception(cause)

internal class ExternalWifiStoreToken internal constructor(
    val generation: Long,
    val networkKey: String?
)

internal class YoutubeExternalStore private constructor(
    private val backend: ExternalStoreBackend,
    private var state: ExternalStoreSnapshot,
    private var blocked: Boolean
) {
    private var active: ExternalWifiStoreToken? = null
    private var activePlan: YoutubeExternalProbePlan? = null

    /** Do not reset a corrupted stored high-water; caller can still use the built-in strategy. */
    fun isBlocked() = blocked
    fun snapshot() = state.copy(networks = state.networks.toMap())

    /** Record observed stable provenance on a manual check, even when zero candidates are compatible. */
    fun observe(update: ExternalStrategyImport, checkedEpochSeconds: Long): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!ExternalStoreRules.validOrigin(update.origin) ||
            !ExternalStoreRules.validEpoch(checkedEpochSeconds)) return ExternalStoreResult.Rejected
        val old = state.highWater
        if (old != null && (update.origin.version < old.version ||
                (update.origin.version == old.version && update.origin != old))) {
            return ExternalStoreResult.Rejected
        }
        // Avoid needless flash writes if the same completed check is replayed.
        val next = state.copy(highWater = update.origin, lastCheckedEpochSeconds =
            maxOf(state.lastCheckedEpochSeconds ?: checkedEpochSeconds, checkedEpochSeconds))
        if (next == state) return ExternalStoreResult.NoChange
        val result = save(next)
        if (result == ExternalStoreResult.Saved && old != update.origin) revoke()
        return result
    }

    /** Called only for a currently validated physical Wi-Fi via the existing coordinator. */
    fun begin(generation: Long, opaqueNetworkKey: String?): ExternalWifiStoreToken {
        require(generation > 0L)
        val token = ExternalWifiStoreToken(generation, opaqueNetworkKey?.takeIf(ExternalStoreRules::validKey))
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
    fun startProbe(token: ExternalWifiStoreToken, currentGeneration: Long,
                   update: ExternalStrategyImport, startedElapsedMs: Long): YoutubeExternalProbePlan? {
        if (blocked || !validSession(token, currentGeneration) || token.networkKey == null ||
            update.origin != state.highWater || activePlan != null || update.candidates.isEmpty() ||
            update.candidates.size > YoutubeExternalStrategySource.MAX_ROWS ||
            update.candidates.any { it.origin != update.origin || !ExternalStoreRules.validCandidate(it) })
            return null
        if (startedElapsedMs !in 0..Long.MAX_VALUE - 30_000L) return null
        return YoutubeExternalProbePlan(update.candidates, currentGeneration, startedElapsedMs).also {
            activePlan = it
        }
    }

    /** Built-in is selected by caller when null. No cross-network application of guessed strategies. */
    fun lastWorking(token: ExternalWifiStoreToken, currentGeneration: Long): ExternalWorkingCandidate? {
        if (blocked || !validSession(token, currentGeneration)) return null
        val network = token.networkKey ?: return null
        return state.networks[network]?.current
    }

    /**
     * Requires proven local playback from the exact active probe plan/wifi generation.
     * Caller does not supply an unattested winner object or source/command data.
     */
    fun promote(token: ExternalWifiStoreToken, currentGeneration: Long,
                plan: YoutubeExternalProbePlan, verifiedEpochSeconds: Long): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!validSession(token, currentGeneration) || activePlan !== plan || !ExternalStoreRules.validEpoch(verifiedEpochSeconds))
            return ExternalStoreResult.Rejected
        val network = token.networkKey ?: return ExternalStoreResult.Rejected
        val winner = plan.winner(currentGeneration) ?: return ExternalStoreResult.Rejected
        val candidate = winner.candidate
        if (candidate.origin != state.highWater || !ExternalStoreRules.validCandidate(candidate))
            return ExternalStoreResult.Rejected
        // Consume token: a failed disk write cannot silently retry with stale playback evidence.
        revoke()
        val current = ExternalWorkingCandidate(candidate.origin, candidate.row, candidate.tlsSplitBytes,
            verifiedEpochSeconds)
        val old = state.networks[network]
        if (old != null && ExternalStoreRules.sameIdentity(old.current, current))
            return ExternalStoreResult.NoChange
        val entries = LinkedHashMap(state.networks)
        entries.remove(network)
        entries[network] = ExternalNetworkHistory(current, old?.current)
        while (entries.size > ExternalStoreRules.MAX_NETWORKS) entries.remove(entries.keys.first())
        return save(state.copy(networks = entries.toMap()))
    }

    /**
     * Call ONLY after confirmed local strategy failure, never network loss/ordinary timeout.
     * Explicit failure identity and generation fence prevent stale rollback of a newer LKG.
     */
    fun rollback(token: ExternalWifiStoreToken, currentGeneration: Long,
                 confirmedFailed: ExternalWorkingCandidate): ExternalStoreResult {
        if (blocked) return ExternalStoreResult.Blocked
        if (!validSession(token, currentGeneration)) return ExternalStoreResult.Rejected
        val network = token.networkKey ?: return ExternalStoreResult.Rejected
        val history = state.networks[network] ?: return ExternalStoreResult.NoChange
        if (history.current != confirmedFailed) return ExternalStoreResult.Rejected
        revoke()
        val next = LinkedHashMap(state.networks)
        if (history.previous == null) next.remove(network)
        else next[network] = ExternalNetworkHistory(history.previous, null)
        // Do not lower source high-water; rolled-back candidates cannot be promoted from stale tags.
        return save(state.copy(networks = next.toMap()))
    }

    private fun validSession(token: ExternalWifiStoreToken, generation: Long) =
        active === token && token.generation == generation

    private fun save(next: ExternalStoreSnapshot): ExternalStoreResult = try {
        val bytes = ExternalStoreCodec.encode(next)
        backend.write(bytes)
        state = next
        ExternalStoreResult.Saved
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
        private fun initial() = ExternalStoreSnapshot(null, null, emptyMap())
        fun open(backend: ExternalStoreBackend): YoutubeExternalStore = try {
            val raw = backend.read()
            if (raw == null) YoutubeExternalStore(backend, initial(), false)
            else {
                val restored = ExternalStoreCodec.decode(raw)
                YoutubeExternalStore(backend, restored ?: initial(), restored == null)
            }
        } catch (_: Exception) {
            YoutubeExternalStore(backend, initial(), true)
        }
    }
}

internal object ExternalStoreRules {
    const val MAX_NETWORKS = 32
    private val sha = Regex("[0-9a-f]{40}")
    private val key = Regex("[0-9a-f]{64}")
    fun validKey(value: String) = key.matches(value)
    fun validEpoch(value: Long) = value in 1..253_402_300_799L
    fun validOrigin(origin: ExternalStrategyOrigin): Boolean =
        YoutubeExternalStrategySource.parseVersion(origin.tag) == origin.version &&
            sha.matches(origin.commitSha) && sha.matches(origin.blobSha)
    // Keep independently fixed exact staged capability; changing it requires store schema/native audit.
    fun validCandidate(candidate: ExternalStrategyCandidate) = validOrigin(candidate.origin) &&
        candidate.row in 1..YoutubeExternalStrategySource.MAX_ROWS && candidate.tlsSplitBytes == 1
    fun validWorking(candidate: ExternalWorkingCandidate) =
        validCandidate(ExternalStrategyCandidate(candidate.origin, candidate.row, candidate.tlsSplitBytes)) &&
            validEpoch(candidate.verifiedEpochSeconds)
    fun sameIdentity(first: ExternalWorkingCandidate, second: ExternalWorkingCandidate) =
        first.origin == second.origin && first.row == second.row && first.tlsSplitBytes == second.tlsSplitBytes
}
