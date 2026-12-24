package org.olcbox.app.vpn

import org.olcbox.app.data.model.LocationConfig
import org.olcbox.app.net.LocationKind

/** The primary profile remains the only owner of the key and routing policy. */
internal object ReservePlan338 {
    private val talk = Regex("""https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ktalk\.ru/[A-Za-z0-9_-]{3,64}""")
    private val dion = Regex("""https://dion\.vc/event/[A-Za-z0-9_-]{1,256}""")
    const val AUTO = "auto"
    const val MTS = "mtslink"
    const val TALK = "ktalk"
    const val DION = "dion"

    fun provider(room: String): String? = when {
        room.length > 300 -> null
        talk.matches(room) -> TALK
        dion.matches(room) -> DION
        else -> null
    }

    /** Existing primary key is authoritative. Full Manager URI must match it.
     * Raw HTTPS remains accepted for previous installations. The optional label is
     * display-only and is never imported as the account name. */
    fun roomFromClipboard(raw: String, currentKey: String): String? {
        val value = raw.trim()
        if (value.length > 1024) return null
        val plain = value.removeSuffix("/")
        if (provider(plain) != null) return plain
        val match = Regex("""olcrtc://(ktalk|dion)\?(datachannel|vp8channel)@(https://[^#\s]+)#([A-Fa-f0-9]{64})(?:\$[^\r\n]*)?""")
            .matchEntire(value) ?: return null
        val (carrier, transport, room, key) = match.destructured
        if (!key.equals(currentKey, ignoreCase = true)) return null
        if (provider(room) != carrier) return null
        if (transport != if (carrier == TALK) "datachannel" else "vp8channel") return null
        return room
    }

    fun eligible(base: LocationConfig): Boolean =
        base.kind == LocationKind.Olcrtc && base.bypassProvider == MTS &&
            base.isComplete() && base.key.length == 64 && base.key.all { it in "0123456789abcdefABCDEF" }

    // Stale or invalid settings should fall back visibly to automatic selection.
    fun availableMode(mode: String?, rooms: Map<String, String>): String {
        val value = mode ?: AUTO
        return when (value) {
            AUTO, MTS -> value
            TALK, DION -> if (rooms[value]?.let(::provider) == value) value else AUTO
            else -> AUTO
        }
    }

    fun order(base: LocationConfig, rooms: Map<String, String>, mode: String, mobile: Boolean): List<LocationConfig> {
        if (!eligible(base) || mode == MTS) return listOf(base)
        val backups = listOf(TALK, DION).mapNotNull { carrier ->
            val room = rooms[carrier]?.takeIf { provider(it) == carrier } ?: return@mapNotNull null
            LocationConfig(
                name = base.name, id = room, key = base.key, bypassProvider = carrier,
                transport = if (carrier == TALK) "datachannel" else "vp8channel"
            ).normalized()
        }
        if (mode != AUTO) return listOf(backups.firstOrNull { it.bypassProvider == mode } ?: base)
        return listOf(base) + backups
    }

    // One pass. A stop or network generation change always wins, including
    // while Android is awaiting a provider. The engine cleans up each failure.
    suspend fun start(plan: List<LocationConfig>, valid: () -> Boolean,
                      attempt: suspend (LocationConfig, Boolean) -> Boolean): Boolean {
        for ((i, candidate) in plan.withIndex()) {
            if (!valid()) return false
            if (attempt(candidate, i == plan.lastIndex)) return valid()
        }
        return false
    }
}
