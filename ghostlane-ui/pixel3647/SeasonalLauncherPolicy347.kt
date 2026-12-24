package org.olcbox.app

import java.time.LocalDate
import java.time.ZoneId

/** Date-only one-time decision, no periodic work or connectivity dependencies. */
internal object SeasonalLauncherPolicy347 {
    val cutoff: LocalDate = LocalDate.of(2027, 1, 10)
    enum class Decision { NONE, SCHEDULE, COMPLETE }
    fun decide(api: Int, today: LocalDate, completed: Boolean): Decision = when {
        api < 33 || completed -> Decision.NONE
        today.isBefore(cutoff) -> Decision.SCHEDULE
        else -> Decision.COMPLETE
    }
    fun cutoffMillis(zone: ZoneId): Long = cutoff.atStartOfDay(zone).toInstant().toEpochMilli()
}
