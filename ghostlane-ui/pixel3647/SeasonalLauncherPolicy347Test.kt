package org.olcbox.app

import org.junit.Assert.*
import org.junit.Test
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

class SeasonalLauncherPolicy347Test {
    @Test fun beforeCutoffSchedulesOnlyOneEvent() {
        assertEquals(SeasonalLauncherPolicy347.Decision.SCHEDULE,
            SeasonalLauncherPolicy347.decide(37, LocalDate.of(2027,1,9), false))
    }
    @Test fun cutoffAndLaterComplete() {
        for (day in listOf(LocalDate.of(2027,1,10), LocalDate.of(2027,1,11), LocalDate.of(2028,1,1)))
            assertEquals(SeasonalLauncherPolicy347.Decision.COMPLETE,
                SeasonalLauncherPolicy347.decide(35, day, false))
    }
    @Test fun completedAndLegacyAreInert() {
        assertEquals(SeasonalLauncherPolicy347.Decision.NONE,
            SeasonalLauncherPolicy347.decide(37, LocalDate.of(2026,12,24), true))
        assertEquals(SeasonalLauncherPolicy347.Decision.NONE,
            SeasonalLauncherPolicy347.decide(32, LocalDate.of(2027,1,10), false))
    }
    @Test fun localCutoffNotUtcMidnight() {
        val deadline = SeasonalLauncherPolicy347.cutoffMillis(ZoneId.of("Europe/Samara"))
        assertEquals(Instant.parse("2027-01-09T20:00:00Z").toEpochMilli(), deadline)
        assertEquals(Instant.parse("2027-01-10T00:00:00Z").toEpochMilli(),
            SeasonalLauncherPolicy347.cutoffMillis(ZoneId.of("UTC")))
    }
}
