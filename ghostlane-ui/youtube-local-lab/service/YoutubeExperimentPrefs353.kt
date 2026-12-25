package org.olcbox.app.vpn

import android.content.Context

/** One user preference; no singleton listener, IO task, timer or observer.
 * Only settings UI and a deliberate VPN start read it. */
internal object YoutubeExperimentPrefs353 {
    private const val FILE = "obhodus_youtube_experiment"
    private const val ENABLED = "enabled"
    fun enabled(context: Context): Boolean =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getBoolean(ENABLED, false)
    fun set(context: Context, enabled: Boolean): Boolean =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().putBoolean(ENABLED, enabled).commit()
}
