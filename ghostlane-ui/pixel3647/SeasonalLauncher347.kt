package org.olcbox.app

import android.app.Activity
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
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

/** App-local, one-shot, non-waking seasonal icon change. No networking. */
internal object SeasonalLauncherController347 {
    private const val PREFS = "obhodus_seasonal_launcher_347"
    private const val DONE = "completed"
    private const val SCHEDULED_AT = "scheduled_at"
    private const val ACTION_CUTOFF = "org.olcbox.app.action.SEASONAL_ICON_CUTOFF_347"
    private const val REQUEST = 34710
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
            SeasonalLauncherPolicy347.Decision.SCHEDULE -> schedule(context, force = false, overdue = false)
            SeasonalLauncherPolicy347.Decision.COMPLETE -> complete(context)
        }
    }

    /** Reboot can erase alarms. Restore a single alarm, not periodic tasks.
     * If BOOT_COMPLETED is delivered on the first launch after force-stop,
     * the stable Activity itself handles the date; no alias/startup race.
     */
    @Synchronized fun onBoot(context: Context) {
        when (decision(context)) {
            SeasonalLauncherPolicy347.Decision.NONE -> Unit
            SeasonalLauncherPolicy347.Decision.SCHEDULE -> schedule(context, force = true, overdue = false)
            SeasonalLauncherPolicy347.Decision.COMPLETE -> schedule(context, force = true, overdue = true)
        }
    }

    @Synchronized fun onAlarm(context: Context) {
        when (decision(context)) {
            SeasonalLauncherPolicy347.Decision.NONE -> Unit
            // Clock/zone changed since scheduling: replace only the same one-shot.
            SeasonalLauncherPolicy347.Decision.SCHEDULE -> schedule(context, force = true, overdue = false)
            SeasonalLauncherPolicy347.Decision.COMPLETE -> complete(context)
        }
    }

    private fun pending(context: Context, flags: Int): PendingIntent? =
        PendingIntent.getBroadcast(context, REQUEST,
            Intent(context, SeasonalLauncherCutoff347::class.java).setAction(ACTION_CUTOFF),
            PendingIntent.FLAG_IMMUTABLE or flags)

    private fun schedule(context: Context, force: Boolean, overdue: Boolean) {
        // Credential-locked boot is not used: preserve launcher DB/pin updates
        // until the user is unlocked, then receive ordinary BOOT_COMPLETED.
        if (!context.getSystemService(UserManager::class.java).isUserUnlocked) return
        val alarms = context.getSystemService(AlarmManager::class.java)
        val state = prefs(context)
        val deadline = SeasonalLauncherPolicy347.cutoffMillis(ZoneId.systemDefault())
        val at = if (overdue) maxOf(deadline, System.currentTimeMillis() + 60_000L) else deadline
        val existing = pending(context, PendingIntent.FLAG_NO_CREATE)
        if (!force && existing != null && state.getLong(SCHEDULED_AT, -1L) == at) return
        val event = pending(context, PendingIntent.FLAG_UPDATE_CURRENT) ?: return
        if (force || existing != null) alarms.cancel(event)
        alarms.set(AlarmManager.RTC, at, event)
        state.edit().putLong(SCHEDULED_AT, at).apply()
    }

    private fun complete(context: Context) {
        if (Build.VERSION.SDK_INT < 33 || !context.getSystemService(UserManager::class.java).isUserUnlocked) return
        val pm = context.packageManager
        val normal = ComponentName(context.packageName, "org.olcbox.app.SeasonalLauncherNormal347")
        val holiday = ComponentName(context.packageName, "org.olcbox.app.SeasonalLauncherHoliday347")
        val receiver = ComponentName(context, SeasonalLauncherCutoff347::class.java)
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
            pending(context, PendingIntent.FLAG_NO_CREATE)?.let {
                context.getSystemService(AlarmManager::class.java).cancel(it)
                it.cancel()
            }
            if (pm.getComponentEnabledSetting(receiver) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
                pm.setComponentEnabledSetting(receiver, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
            // Persist only after the actual transition and clean-up succeeded.
            doneInProcess = prefs(context).edit().remove(SCHEDULED_AT).putBoolean(DONE, true).commit()
        } catch (_: RuntimeException) {
            // No retry loop. Next ordinary UI entry may safely finish the switch.
            Log.w("SeasonalLauncher", "One-time launcher change not completed")
        }
    }

    fun isCutoff(intent: Intent): Boolean = intent.action == ACTION_CUTOFF
}

/** Disabled permanently after the successful date transition. */
class SeasonalLauncherCutoff347 : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) SeasonalLauncherController347.onBoot(context)
        else if (SeasonalLauncherController347.isCutoff(intent)) SeasonalLauncherController347.onAlarm(context)
    }
}
