package org.olcbox.app.vpn

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.os.Build
import android.os.Handler
import android.os.Looper

/**
 * Android event adapter for 334. Owner must be a live, user-enabled controller
 * (foreground service for reliable background observation). This class never
 * starts a service, creates a socket, holds a wake lock or polls.
 *
 * One short debounce after a real event; no recurring task. USER_PRESENT
 * is dynamically registered only while observing, and is best-effort.
 */
internal class SmartNetworkObserver334(
    context: Context,
    private val onNetwork: (SmartNetworkSnapshot, Boolean) -> Unit
) : AutoCloseable {
    private val app = context.applicationContext
    private val cm = app.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    private val handler = Handler(Looper.getMainLooper())
    private var running = false
    private var physicalRegistered = false
    private var defaultRegistered = false
    private var unlockRegistered = false
    private var unlockPending = false
    private var deliveryPending = false

    private val deliver = Runnable {
        deliveryPending = false
        if (running) {
            val unlocked = unlockPending
            unlockPending = false
            onNetwork(snapshot(), unlocked)
        }
    }

    private fun changed(unlocked: Boolean = false) {
        // Network callbacks may come from a connectivity thread.
        handler.post {
            if (running) {
                unlockPending = unlockPending || unlocked
                // Batch callback bursts without pushing the deadline forever.
                if (unlocked) {
                    handler.removeCallbacks(deliver)
                    deliveryPending = false
                }
                if (!deliveryPending) {
                    deliveryPending = true
                    handler.postDelayed(deliver, if (unlocked) 0L else 600L)
                }
            }
        }
    }

    private fun callback() = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) = changed()
        override fun onLost(network: Network) = changed()
        override fun onCapabilitiesChanged(network: Network, caps: NetworkCapabilities) = changed()
    }
    private val physical = callback()
    private val default = callback()
    private val unlock = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action == Intent.ACTION_USER_PRESENT) changed(unlocked = true)
        }
    }

    /** Main thread. Partial registration is unwound on error. */
    fun start(): Boolean {
        check(Looper.myLooper() == Looper.getMainLooper())
        if (running) return true
        running = true
        return try {
            val request = NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
                .build()
            cm.registerNetworkCallback(request, physical)
            physicalRegistered = true
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                cm.registerDefaultNetworkCallback(default)
                defaultRegistered = true
            }
            val filter = IntentFilter(Intent.ACTION_USER_PRESENT)
            if (Build.VERSION.SDK_INT >= 33)
                app.registerReceiver(unlock, filter, Context.RECEIVER_NOT_EXPORTED)
            else {
                @Suppress("DEPRECATION")
                app.registerReceiver(unlock, filter)
            }
            unlockRegistered = true
            changed()
            true
        } catch (_: RuntimeException) {
            close()
            false
        }
    }

    fun onForeground() = changed(unlocked = true)

    private fun kind(caps: NetworkCapabilities?): SmartPhysicalNetwork {
        if (caps == null || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN))
            return SmartPhysicalNetwork.Unknown
        return when {
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> SmartPhysicalNetwork.Wifi
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> SmartPhysicalNetwork.Cellular
            else -> SmartPhysicalNetwork.Other
        }
    }

    @Suppress("DEPRECATION")
    private fun snapshot(): SmartNetworkSnapshot {
        return try {
            val active = kind(cm.getNetworkCapabilities(cm.activeNetwork ?: return fallback()))
            val candidates = cm.allNetworks.mapNotNull { cm.getNetworkCapabilities(it) }
                .filter { it.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                    it.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) }
            SmartNetworkSnapshot(active,
                candidates.any { kind(it) == SmartPhysicalNetwork.Wifi &&
                    it.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) },
                candidates.any { kind(it) == SmartPhysicalNetwork.Cellular })
        } catch (_: RuntimeException) {
            SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown, false, false)
        }
    }

    @Suppress("DEPRECATION")
    private fun fallback(): SmartNetworkSnapshot {
        val candidates = cm.allNetworks.mapNotNull { cm.getNetworkCapabilities(it) }
            .filter { it.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                it.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) }
        return SmartNetworkSnapshot(SmartPhysicalNetwork.Unknown,
            candidates.any { kind(it) == SmartPhysicalNetwork.Wifi &&
                it.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) },
            candidates.any { kind(it) == SmartPhysicalNetwork.Cellular })
    }

    override fun close() {
        check(Looper.myLooper() == Looper.getMainLooper())
        running = false
        unlockPending = false
        handler.removeCallbacks(deliver)
        deliveryPending = false
        if (physicalRegistered) runCatching { cm.unregisterNetworkCallback(physical) }
        if (defaultRegistered) runCatching { cm.unregisterNetworkCallback(default) }
        if (unlockRegistered) runCatching { app.unregisterReceiver(unlock) }
        physicalRegistered = false
        defaultRegistered = false
        unlockRegistered = false
    }
}
