package org.olcbox.app

internal object LauncherMigrationPolicy106 {
    const val oldJobId = 34710
    const val oldPreferences = "obhodus_seasonal_launcher_347"
    const val oldJobClass = "org.olcbox.app.SeasonalLauncherCutoffJob347"
    fun shouldCancel(id: Int, servicePackage: String, serviceClass: String, ownPackage: String): Boolean =
        id == oldJobId && servicePackage == ownPackage && serviceClass == oldJobClass
}
