package org.olcbox.app

import android.app.Activity
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.UserManager
import android.util.Log
import java.time.LocalDate
import java.time.ZoneId

/**
 * Launcher aliases never target the VPN-owning UI activity. Their one-shot
 * forwarding activity has its own task affinity and finishes immediately.
 * Changing an alias cannot remove the stable AppActivity task.
 */
class SeasonalLauncherEntry347 : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        startActivity(Intent(this, AppActivity::class.java).setAction(Intent.ACTION_MAIN)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP))
        finish()
    }
}

/** App-local, OS-persisted one-shot seasonal icon change. No networking. */
internal object SeasonalLauncherController347 {
    private const val PREFS = "obhodus_seasonal_launcher_347"
    private const val DONE = "completed"
    private const val SCHEDULED_AT = "scheduled_at"
    private const val JOB_ID = 34710
    @Volatile private var doneInProcess = false

    private fun prefs(context: Context) =
        context.createDeviceProtectedStorageContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun decision(context: Context): SeasonalLauncherPolicy347.Decision {
        if (Build.VERSION.SDK_INT < 33 || doneInProcess) return SeasonalLauncherPolicy347.Decision.NONE
        if (prefs(context).getBoolean(DONE, false)) {
            doneInProcess = true
            return SeasonalLauncherPolicy347.Decision.NONE
        }
        return SeasonalLauncherPolicy347.decide(Build.VERSION.SDK_INT, LocalDate.now(), false)
    }

    /** Called only by the stable UI's entry points; completed state is inert. */
    @Synchronized fun onEntry(context: Context) {
        when (decision(context)) {
            SeasonalLauncherPolicy347.Decision.NONE -> Unit
            SeasonalLauncherPolicy347.Decision.SCHEDULE -> schedule(context, force = false)
            SeasonalLauncherPolicy347.Decision.COMPLETE -> complete(context)
        }
    }

    /** System JobScheduler persists the one-shot across reboot. */
    @Synchronized fun onJob(context: Context) {
        when (decision(context)) {
            SeasonalLauncherPolicy347.Decision.NONE -> Unit
            // Clock/zone changed since scheduling: replace only the same one-shot.
            SeasonalLauncherPolicy347.Decision.SCHEDULE -> schedule(context, force = true)
            SeasonalLauncherPolicy347.Decision.COMPLETE -> complete(context)
        }
    }

    private fun schedule(context: Context, force: Boolean) {
        if (context.getSystemService(UserManager::class.java)?.isUserUnlocked != true) return
        try {
            val scheduler = context.getSystemService(JobScheduler::class.java) ?: return
            val state = prefs(context)
            val deadline = SeasonalLauncherPolicy347.cutoffMillis(ZoneId.systemDefault())
            val existing = scheduler.getPendingJob(JOB_ID)
            if (!force && existing != null && state.getLong(SCHEDULED_AT, -1L) == deadline) return
            if (existing != null) scheduler.cancel(JOB_ID)
            val info = JobInfo.Builder(JOB_ID, ComponentName(context, SeasonalLauncherCutoffJob347::class.java))
                .setPersisted(true)
                .setMinimumLatency(maxOf(0L, deadline - System.currentTimeMillis()))
                .build()
            if (scheduler.schedule(info) == JobScheduler.RESULT_SUCCESS) {
                state.edit().putLong(SCHEDULED_AT, deadline).apply()
            } else {
                Log.w("SeasonalLauncher", "One-time launcher job not scheduled")
            }
        } catch (_: RuntimeException) {
            // No retry loop; next normal UI entry can schedule or finish.
            Log.w("SeasonalLauncher", "One-time launcher job unavailable")
        }
    }

    private fun complete(context: Context) {
        if (Build.VERSION.SDK_INT < 33 || context.getSystemService(UserManager::class.java)?.isUserUnlocked != true) return
        val pm = context.packageManager
        val normal = ComponentName(context.packageName, "org.olcbox.app.SeasonalLauncherNormal347")
        val holiday = ComponentName(context.packageName, "org.olcbox.app.SeasonalLauncherHoliday347")
        val service = ComponentName(context, SeasonalLauncherCutoffJob347::class.java)
        try {
            // One atomic PackageManager notification, both flags identical,
            // no app/process kill. The always-enabled AppActivity is untouched.
            if (pm.getComponentEnabledSetting(normal) != PackageManager.COMPONENT_ENABLED_STATE_ENABLED ||
                pm.getComponentEnabledSetting(holiday) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED) {
                pm.setComponentEnabledSettings(listOf(
                    PackageManager.ComponentEnabledSetting(normal, PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP),
                    PackageManager.ComponentEnabledSetting(holiday, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
                ))
            }
            context.getSystemService(JobScheduler::class.java)?.cancel(JOB_ID)
            if (pm.getComponentEnabledSetting(service) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
                pm.setComponentEnabledSetting(service, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
            // Persist only after the actual transition and clean-up succeeded.
            doneInProcess = prefs(context).edit().remove(SCHEDULED_AT).putBoolean(DONE, true).commit()
        } catch (_: RuntimeException) {
            // No retry loop. Next ordinary UI entry may safely finish the switch.
            Log.w("SeasonalLauncher", "One-time launcher change not completed")
        }
    }

}

/** OS-persisted one-shot. No boot receiver, polling, WorkManager or retry loop. */
class SeasonalLauncherCutoffJob347 : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        SeasonalLauncherController347.onJob(applicationContext)
        return false
    }
    override fun onStopJob(params: JobParameters): Boolean = false
}
