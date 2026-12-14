// Appended to the existing Android VPN service source by prepare_power.py.
private object Power331 {
    // All reads are on the existing baseline/reset/5-minute watchdog path.
    // null receiver queries the sticky value once and creates no subscription.
    fun read(context: android.content.Context, manager: android.os.BatteryManager?): String {
        fun property(key: Int) = runCatching { manager?.getIntProperty(key) }.getOrNull()
        val level = property(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val raw = property(android.os.BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER)
        val charging = if (android.os.Build.VERSION.SDK_INT >= 23) {
            runCatching { manager?.isCharging }.getOrNull()
        } else null
        val temperature = runCatching {
            context.registerReceiver(null, android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED))
                ?.getIntExtra(android.os.BatteryManager.EXTRA_TEMPERATURE, Int.MIN_VALUE)
        }.getOrNull()
        return fields(level, raw, charging, temperature)
    }

    fun fields(level: Int?, counter: Int?, charging: Boolean?, temp: Int?): String {
        val pct = level?.takeIf { it in 0..100 }
        val raw = counter?.takeIf { it > 0 }
        // Broad phone/tablet plausibility check, never infer a multiplier.
        val status = when {
            raw == null -> "missing"
            pct == null || pct < 2 -> "unverified"
            raw * 100L !in (200_000L * pct)..(30_000_000L * pct) -> "suspect_scale"
            else -> "plausible"
        }
        val charge = raw?.takeIf { status == "plausible" }
        val temperature = temp?.takeIf { it in -400..1000 }
        return "battery_pct=${pct ?: "unknown"} charge_uah=${charge ?: "unknown"} " +
            "charging_at_sample=${charging ?: "unknown"} charge_raw=${raw ?: "unknown"} " +
            "charge_status=$status temp_deci_c=${temperature ?: "unknown"}"
    }
}
