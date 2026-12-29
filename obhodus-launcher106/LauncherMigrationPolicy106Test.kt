package org.olcbox.app

import org.junit.Assert.*
import org.junit.Test

class LauncherMigrationPolicy106Test {
    private val app = "org.proofkit.app.vpnflowpixel36updateawg"
    private val p = LauncherMigrationPolicy106
    @Test fun ownLegacyJobOnly() { assertTrue(p.shouldCancel(34710, app, p.oldJobClass, app)) }
    @Test fun unrelatedJobsNeverCancelled() {
        for (id in listOf(0, 34709, 34711, Int.MAX_VALUE)) assertFalse(p.shouldCancel(id, app, p.oldJobClass, app))
        assertFalse(p.shouldCancel(34710, app, "org.olcbox.app.VpnService", app))
    }
    @Test fun otherPackageNeverCancelled() { assertFalse(p.shouldCancel(34710, "other.app", p.oldJobClass, app)) }
    @Test fun cleanupPreferenceIsExact() { assertEquals("obhodus_seasonal_launcher_347", p.oldPreferences) }
}
