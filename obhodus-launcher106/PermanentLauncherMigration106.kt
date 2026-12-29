package org.olcbox.app

import android.app.job.JobScheduler
import android.content.Context
import android.os.Build

/** Retires the legacy seasonal launcher's own persisted state on process startup. */
internal object PermanentLauncherMigration106 {
    fun cleanup(context: Context) {
        try {
            val scheduler = context.getSystemService(JobScheduler::class.java)
            val job = scheduler?.getPendingJob(LauncherMigrationPolicy106.oldJobId)
            if (job != null && LauncherMigrationPolicy106.shouldCancel(
                    job.id, job.service.packageName, job.service.className, context.packageName
                )) scheduler?.cancel(job.id)
        } catch (_: RuntimeException) {
            // Missing legacy job/service does not prevent normal app startup.
        }
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                val dp = context.createDeviceProtectedStorageContext()
                dp.deleteSharedPreferences(LauncherMigrationPolicy106.oldPreferences)
            }
        } catch (_: RuntimeException) {
            // No new state, background timer, or retry.
        }
    }
}
