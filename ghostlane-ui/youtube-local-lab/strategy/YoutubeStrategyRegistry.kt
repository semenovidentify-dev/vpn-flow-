package org.olcbox.app.vpn

/**
 * Caller serializes these events with the existing VPN lifecycle. No clock reads, timers,
 * threads, callbacks, networking, DNS or native process creation here.
 */
internal enum class StrategyInstallResult { Installed, AlreadyInstalled, Invalid, Stale, UnconfirmedCandidate }
internal enum class StrategyOutcome { ConfirmedPlayback, ConfirmedLocalStrategyFailure, Inconclusive }
internal enum class StrategyStatus { BuiltIn, Candidate, LastKnownGood, RolledBack }

internal data class StrategyPreference(val packDigest: String, val strategyId: String)
internal data class StrategySnapshot(
    val current: SignedYoutubePack?,
    val lastGood: SignedYoutubePack?,
    val highWater: Long,
    val lastUpdated: Long?,
    val rolledBack: Boolean,
    val preferences: Map<String, StrategyPreference>
)
internal data class StrategyInfo(val version: Long, val issued: Long, val updated: Long?, val status: StrategyStatus)
internal class StrategyAttempt internal constructor(
    val generation: Long,
    val strategy: YoutubeStrategy,
    val packDigest: String,
    val networkKey: String?
)

internal class YoutubeStrategyRegistry(pinnedKey: ByteArray?) {
    private val pinnedKey = pinnedKey?.copyOf()
    private val builtIn = VerifiedYoutubePack.builtIn()
    private var current = builtIn
    private var lastGood = builtIn
    private var highWater = 0L
    private var lastUpdated: Long? = null
    private var rolledBack = false
    private val preferences = LinkedHashMap<String, StrategyPreference>()
    private var activeAttempt: StrategyAttempt? = null

    /** This registry should be lazily created by enabled-mode UI or explicit manual update. */
    fun install(envelope: SignedYoutubePack, completedEpochSeconds: Long): StrategyInstallResult {
        val key = pinnedKey ?: return StrategyInstallResult.Invalid
        if (completedEpochSeconds <= 0L) return StrategyInstallResult.Invalid
        val verified = VerifiedYoutubePack.verify(envelope, key) ?: return StrategyInstallResult.Invalid
        if (verified.version == current.version && verified.digest == current.digest)
            return StrategyInstallResult.AlreadyInstalled
        if (verified.version <= highWater) return StrategyInstallResult.Stale
        // Do not discard an unresolved candidate; resolve it from real playback or explicit rollback.
        if (current.digest != lastGood.digest) return StrategyInstallResult.UnconfirmedCandidate
        highWater = verified.version
        current = verified
        lastUpdated = completedEpochSeconds
        rolledBack = false
        activeAttempt = null
        return StrategyInstallResult.Installed
    }

    /** Existing validated Wi-Fi generation only. null network key means no persistent preference. */
    fun begin(generation: Long, networkKey: String?, validatedStrategyId: String? = null): StrategyAttempt {
        require(generation > 0)
        val scopedKey = networkKey?.takeIf(::isValidNetworkKey)
        val existing = activeAttempt
        if (existing != null && existing.generation == generation && existing.packDigest == current.digest &&
            existing.networkKey == scopedKey) return existing
        val remembered = scopedKey?.let { preferences[it] }
        val strategy = validatedStrategyId?.let { current.find(it) ?: error("Unknown strategy") }
            ?: remembered?.takeIf { it.packDigest == current.digest }?.let { current.find(it.strategyId) }
            ?: current.first()
        return StrategyAttempt(generation, strategy, current.digest, scopedKey).also { activeAttempt = it }
    }

    /** Called synchronously on loss/revoke before the native session is closed. */
    fun revoke() { activeAttempt = null }

    /** A stale generation, network loss or ambiguous playback timeout never promotes/rolls back. */
    fun outcome(attempt: StrategyAttempt, result: StrategyOutcome): Boolean {
        if (activeAttempt !== attempt || attempt.packDigest != current.digest) return false
        when (result) {
            StrategyOutcome.Inconclusive -> return false
            StrategyOutcome.ConfirmedPlayback -> {
                lastGood = current
                attempt.networkKey?.let {
                    preferences.remove(it)
                    preferences[it] = StrategyPreference(current.digest, attempt.strategy.id)
                    while (preferences.size > MAX_PREFERENCES) preferences.remove(preferences.keys.first())
                }
                rolledBack = false
            }
            StrategyOutcome.ConfirmedLocalStrategyFailure -> {
                // Already-known-good failure for this network: use normal VPN fallback, not global rollback.
                if (current.digest == lastGood.digest) {
                    activeAttempt = null
                    return false
                }
                current = lastGood
                rolledBack = true
            }
        }
        activeAttempt = null
        return true
    }

    /** Manual rollback for an unresolved candidate; high-water mark prevents replay. */
    fun rejectCandidate(): Boolean {
        if (current.digest == lastGood.digest) return false
        current = lastGood
        rolledBack = true
        activeAttempt = null
        return true
    }

    fun info() = StrategyInfo(current.version, current.issuedEpochSeconds, lastUpdated,
        when {
            rolledBack -> StrategyStatus.RolledBack
            current.digest != lastGood.digest -> StrategyStatus.Candidate
            current.version != 0L -> StrategyStatus.LastKnownGood
            else -> StrategyStatus.BuiltIn
        })
    
    fun snapshot() = StrategySnapshot(current.signed, lastGood.signed, highWater,
        lastUpdated, rolledBack, preferences.toMap())

    /** Reverify persisted signed packs: app-private AtomicFile adapter must enforce size bounds. */
    fun restore(snapshot: StrategySnapshot): Boolean {
        if (activeAttempt != null || highWater != 0L || current.version != 0L || lastGood.version != 0L) return false
        if (snapshot.highWater < 0L || snapshot.highWater > 999_999_999_999L ||
            (snapshot.lastUpdated != null && snapshot.lastUpdated <= 0L) ||
            snapshot.preferences.size > MAX_PREFERENCES) return false
        val key = pinnedKey
        fun checked(pack: SignedYoutubePack?): VerifiedYoutubePack? =
            if (pack == null) builtIn else key?.let { VerifiedYoutubePack.verify(pack, it) }
        val restoredCurrent = checked(snapshot.current) ?: return false
        val restoredGood = checked(snapshot.lastGood) ?: return false
        if (restoredCurrent.version > snapshot.highWater || restoredGood.version > restoredCurrent.version ||
            (restoredGood.version == restoredCurrent.version && restoredGood.digest != restoredCurrent.digest) ||
            (snapshot.rolledBack && restoredCurrent.digest != restoredGood.digest)) return false
        if (snapshot.preferences.keys.any { !isValidNetworkKey(it) }) return false
        current = restoredCurrent
        lastGood = restoredGood
        highWater = maxOf(highWater, snapshot.highWater)
        lastUpdated = snapshot.lastUpdated
        rolledBack = snapshot.rolledBack
        activeAttempt = null
        preferences.clear()
        for ((network, preference) in snapshot.preferences) {
            val pack = listOf(restoredCurrent, restoredGood, builtIn).find { it.digest == preference.packDigest }
            if (pack?.find(preference.strategyId) != null) preferences[network] = preference
        }
        return true
    }

    companion object {
        private const val MAX_PREFERENCES = 32
        // Opaque installation-scoped HMAC, never SSID, BSSID, public IP or location data.
        private val networkKeyPattern = Regex("[0-9a-f]{64}")
        private fun isValidNetworkKey(value: String) = networkKeyPattern.matches(value)
    }
}
