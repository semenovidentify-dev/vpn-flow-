package org.olcbox.app.net

import org.olcbox.app.data.model.LocationConfig

/** A single account credential for two rooms, with one shared secret.
 * No provider-specific secret is accepted or stored. */
internal object BundleUri343 {
    const val PREFIX = "olcrtc-bundle://v1?"
    private val mts = Regex("""https://my\.mts-link\.ru/j/[0-9]{1,32}/[0-9]{1,32}""")
    private val ktalk = Regex("""https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ktalk\.ru/[A-Za-z0-9_-]{3,64}""")
    private val hexKey = Regex("[0-9A-Fa-f]{64}")
    private val required = setOf("mts", "ktalk", "key", "name")

    fun validMts(room: String) = mts.matches(room)
    fun validKtalk(room: String) = ktalk.matches(room)
    fun validKey(key: String) = hexKey.matches(key)
    private fun validName(name: String) = name.length in 1..96 && name == name.trim() &&
        name.none { it.code < 32 || it.code in 127..159 || it in '\u202a'..'\u202e' || it in '\u2066'..'\u2069' }

    fun valid(config: LocationConfig): Boolean = config.kind == LocationKind.Olcrtc &&
        config.bypassProvider == LocationConfig.PROVIDER_MTSLINK &&
        config.transport == LocationConfig.TRANSPORT_VP8CHANNEL &&
        config.vp8Fps == LocationConfig.DEFAULT_VP8_FPS &&
        config.vp8Batch == LocationConfig.DEFAULT_VP8_BATCH &&
        config.failoverRoomIds.isEmpty() && validMts(config.id) && validKey(config.key) &&
        config.bundleKtalkRoom?.let(::validKtalk) == true && validName(config.name)

    fun parse(input: String): LocationConfig? {
        val text = input.trim()
        if (text.length > 2048 || !text.startsWith(PREFIX)) return null
        val pairs = text.removePrefix(PREFIX).split('&')
        if (pairs.size != required.size) return null
        val fields = mutableMapOf<String, String>()
        for (pair in pairs) {
            val name = pair.substringBefore('=')
            if (name !in required || name in fields || '=' !in pair) return null
            val value = decode(pair.substringAfter('=')) ?: return null
            fields[name] = value
        }
        if (fields.keys != required) return null
        val p = LocationConfig(
            name = fields.getValue("name"), id = fields.getValue("mts"), key = fields.getValue("key").lowercase(),
            bypassProvider = LocationConfig.PROVIDER_MTSLINK, transport = LocationConfig.TRANSPORT_VP8CHANNEL,
            bundleKtalkRoom = fields.getValue("ktalk"),
        )
        return p.takeIf(::valid)
    }

    fun format(config: LocationConfig): String {
        require(valid(config))
        return PREFIX + listOf("mts" to config.id, "ktalk" to checkNotNull(config.bundleKtalkRoom),
            "key" to config.key.lowercase(), "name" to config.name).joinToString("&") { (k, v) -> "$k=${encode(v)}" }
    }

    private fun isUnreserved(c: Char) = c in 'A'..'Z' || c in 'a'..'z' || c in '0'..'9' || c in "-._~"
    private fun decode(raw: String): String? {
        if (raw.isEmpty() || raw.length > 1024) return null
        val bytes = ByteArray(raw.length)
        var i = 0
        var n = 0
        while (i < raw.length) {
            val c = raw[i++]
            if (c == '%') {
                if (i + 1 >= raw.length) return null
                val hi = raw[i++].digitToIntOrNull(16) ?: return null
                val lo = raw[i++].digitToIntOrNull(16) ?: return null
                bytes[n++] = ((hi shl 4) or lo).toByte()
            } else {
                if (!isUnreserved(c)) return null
                bytes[n++] = c.code.toByte()
            }
        }
        return try { bytes.copyOf(n).decodeToString(throwOnInvalidSequence = true) }
        catch (_: Exception) { null }
    }

    private fun encode(value: String): String = buildString {
        val digits = "0123456789ABCDEF"
        for (b in value.encodeToByteArray()) {
            val x = b.toInt() and 255
            if (x < 128 && isUnreserved(x.toChar())) append(x.toChar())
            else append('%').append(digits[x shr 4]).append(digits[x and 15])
        }
    }
}
