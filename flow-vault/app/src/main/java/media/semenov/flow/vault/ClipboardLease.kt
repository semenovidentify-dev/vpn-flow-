package media.semenov.flow.vault

import android.content.ClipboardManager
import android.content.Context
import android.os.SystemClock

/** Process-local metadata only. No credential contents or references to an Activity. */
internal class ClipboardLease {
    private var label: String? = null
    private var deadline = 0L
    fun remember(ownedLabel: String, expiresAt: Long) {
        label = ownedLabel
        deadline = expiresAt
    }
    fun due(now: Long): Boolean = label != null && now >= deadline
    /** Null may mean Android denied background access; retain lease and retry on focus.
     * A different accessible label is never cleared. */
    fun ownedExpiredLabel(now: Long, visibleLabel: String?): String? {
        if (!due(now) || visibleLabel == null) return null
        if (visibleLabel != label) {
            label = null; deadline = 0L
            return null
        }
        return label
    }
    fun cleared(ownedLabel: String) {
        if (label == ownedLabel) { label = null; deadline = 0L }
    }
}

internal val vaultClipboardLease = ClipboardLease()

internal fun clearExpiredVaultClipboard(context: Context) {
    val now = SystemClock.elapsedRealtime()
    if (!vaultClipboardLease.due(now)) return
    val board = context.getSystemService(ClipboardManager::class.java) ?: return
    val visibleLabel = runCatching { board.primaryClipDescription?.label?.toString() }.getOrNull()
    val owned = vaultClipboardLease.ownedExpiredLabel(now, visibleLabel) ?: return
    if (runCatching { board.clearPrimaryClip() }.isSuccess) vaultClipboardLease.cleared(owned)
}
