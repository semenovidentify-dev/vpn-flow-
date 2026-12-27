package org.olcbox.app.vpn

/** Shared admission for the transition, last check before JNI and cache writes. */
internal fun youtubeWifi368(
    wifi: Boolean, cellular: Boolean, vpn: Boolean, physical: Boolean,
    internet: Boolean, validated: Boolean, captive: Boolean
): Boolean = wifi && !cellular && !vpn && physical && internet && validated && !captive

/** Process CPU in thousandths of one core. Parallel workers can exceed 1000.
 * A new process, reset or zero duration makes a pair incomparable. */
internal data class ProcessSample368(
    val started: Long, val elapsed: Long, val cpu: Long, val awake: Long
) {
    fun interval(before: ProcessSample368?): String {
        if (before == null || started != before.started || elapsed <= before.elapsed ||
            cpu < before.cpu || awake < before.awake || started < 0 || before.cpu < 0 ||
            before.elapsed < 0 || before.awake < 0) return "cpu_window=baseline"
        val duration = elapsed - before.elapsed
        val used = cpu - before.cpu
        if (used > Long.MAX_VALUE / 1000L) return "cpu_window=baseline"
        return "cpu_window_ms=$duration cpu_used_ms=$used cpu_permille=${used * 1000L / duration} " +
            "device_awake_ms=${awake - before.awake}"
    }
}
