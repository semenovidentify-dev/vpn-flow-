package media.semenov.flow.vault

import java.util.UUID

/** Values are only retained in-process until review; never log or put this class in a Bundle. */
internal class ImportDraft(
    val secret: String,
    val suggestion: SecretSuggestion? = null,
    val login: String? = null,
    val sourcePackage: String? = null,
    val expiresAt: Long,
    val sourceIdentity: TrustedAppIdentity? = null
) {
    override fun toString(): String = "ImportDraft(redacted)"
}

internal data class SecretSuggestion(val service: String, val category: String)

internal object QuickImport {
    const val MAX_SECRET = 4096
    const val MAX_LOGIN = 1024
    const val TTL_MS = 120_000L

    private val known = listOf(
        Regex("sk-ant-api03-[A-Za-z0-9_-]{48,200}") to SecretSuggestion("Claude", "API-ключи"),
        Regex("sk-(?:proj|svcacct)-[A-Za-z0-9_-]{48,200}") to SecretSuggestion("OpenAI", "API-ключи"),
        Regex("gh[pousr]_[A-Za-z0-9]{36}") to SecretSuggestion("GitHub", "API-ключи"),
        Regex("github_pat_[A-Za-z0-9_]{60,120}") to SecretSuggestion("GitHub", "API-ключи"),
        Regex("AIza[A-Za-z0-9_-]{35}") to SecretSuggestion("Google API", "API-ключи")
    )

    fun suggest(value: String): SecretSuggestion? = if (value.length > MAX_SECRET) null else
        known.firstOrNull { (pattern, _) -> pattern.matches(value) }?.second

    /** Direct text only. No URI resolution/HTML, no implicit trimming or extraction. */
    fun plainText(value: CharSequence?): String? {
        if (value == null || value.length !in 1..MAX_SECRET) return null
        val s = value.toString()
        if (s.length !in 1..MAX_SECRET || s.isBlank() || s.any { it.isISOControl() }) return null
        return s
    }

    fun <T> matchesBinding(expectedOrigin: String, actualOrigin: String, expectedPassword: T,
        actualPassword: T, expectedUser: T?, actualUser: T?): Boolean =
        expectedOrigin == actualOrigin && expectedPassword == actualPassword && expectedUser == actualUser

    fun validPackage(value: String): Boolean =
        value.length <= 255 && Regex("[A-Za-z][A-Za-z0-9_]*(?:\\.[A-Za-z][A-Za-z0-9_]*)+").matches(value)
}

/** A single one-use RAM slot for the system's confirmed save flow. The Android launch intent
 * carries only the unpredictable token, never the entered credentials. */
internal object PendingImportReview {
    const val ACTION = "media.semenov.flow.vault.REVIEW_IMPORT"
    const val TOKEN = "review_token"
    private var token: String? = null
    private var draft: ImportDraft? = null

    @Synchronized fun offer(value: ImportDraft): String {
        val nonce = UUID.randomUUID().toString()
        token = nonce; draft = value
        return nonce
    }

    @Synchronized fun take(nonce: String?, now: Long): ImportDraft? {
        val result = draft ?: return null
        if (result.expiresAt <= now) { token = null; draft = null; return null }
        if (nonce == null || nonce != token) return null
        token = null; draft = null
        return result
    }

    @Synchronized fun expire(nonce: String) {
        if (token == nonce) { token = null; draft = null }
    }

    @Synchronized fun clear() { token = null; draft = null }
}
