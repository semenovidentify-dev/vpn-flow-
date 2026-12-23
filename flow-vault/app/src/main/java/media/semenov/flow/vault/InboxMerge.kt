package media.semenov.flow.vault

/** Only a cryptographically verified queue event can reach this merge. Preserve local
 * records; same-ID collisions with differing credentials fail closed. */
internal class InboxCollisionFailure : Exception("Conflicting inbox event ID")
internal class InboxAlreadyQueued : Exception("Event already queued")

internal object InboxMerge {
    private data class Login(val value: String?, val unambiguous: Boolean) {
        override fun toString() = "Login(redacted)"
    }
    private fun canonicalLogin(item: Item): Login {
        val aliases = item.extra.entries.filter {
            it.key.trim().equals("Логин", true) || it.key.trim().equals("Username", true)
        }
        return when {
            aliases.isEmpty() -> Login(null, true)
            aliases.size == 1 && aliases[0].value.isNotBlank() -> Login(aliases[0].value, true)
            else -> Login(null, false)
        }
    }
    private fun sameSource(a: Item, b: Item): Boolean =
        (a.sourceApp != null && a.sourceApp.matches(b.sourceApp)) ||
        (a.sourceApp == null && b.sourceApp == null && a.tags == b.tags && a.tags.startsWith("Приложение: "))

    private fun sameCredential(a: Item, b: Item, sameId: Boolean = false): Boolean {
        if (a.category != "Пароли" || b.category != "Пароли" || a.secret != b.secret || !sameSource(a, b)) return false
        // A same-event exact extra map is enough even for legacy ambiguous labels.
        if (sameId && a.extra == b.extra) return true
        val loginA = canonicalLogin(a); val loginB = canonicalLogin(b)
        return loginA.unambiguous && loginB.unambiguous && loginA.value == loginB.value
    }

    fun shouldAppend(existing: List<Item>, item: Item): Boolean {
        val sameId = existing.firstOrNull { it.id == item.id }
        if (sameId != null) {
            if (!sameCredential(sameId, item, sameId = true)) throw InboxCollisionFailure()
            return false
        }
        // User-added metadata is not another account. Do not guess ambiguous login labels.
        return existing.none { sameCredential(it, item) }
    }
}
