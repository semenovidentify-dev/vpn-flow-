package org.olcbox.app.log

/** Only explicitly allowlisted scalar metadata, collected on export. */
internal object BetaDiagnosticSnapshot {
    fun lines(version: String?, versionCode: Long?, model: String?, sdk: Int,
        temperatureTenths: Int?, level: Int?, scale: Int?, plugged: Int?): List<String> = buildList {
        val safeVersion = version?.takeIf { it.length <= 32 && VERSION.matches(it) }
        add("App version: ${safeVersion ?: "unavailable"}")
        add("App build: ${versionCode?.takeIf { it > 0 } ?: "unavailable"}")
        val family = when (model) {
            "Pixel 9", "Pixel 10" -> model
            else -> "Other Android"
        }
        add("Device: $family; API: ${sdk.takeIf { it in 1..999 } ?: "unavailable"}")
        val temp = temperatureTenths?.takeIf { it in -300..1000 }
        val formatted = temp?.let {
            val abs = kotlin.math.abs(it)
            "${if (it < 0) "-" else ""}${abs / 10}.${abs % 10} C"
        }
        add("Battery temperature (snapshot): ${formatted ?: "unavailable"}")
        val percent = if (level != null && scale != null && scale > 0 && level in 0..scale)
            level.toLong() * 100 / scale else null
        add("Battery level (snapshot): ${percent?.let { "$it%" } ?: "unavailable"}")
        val power = when {
            plugged == 0 -> "unplugged"
            plugged != null && plugged in 1..15 -> "plugged"
            else -> "unavailable"
        }
        add("Power source: $power")
    }

    private val VERSION = Regex("[0-9]+\\.[0-9]+\\.[0-9]+")
}
