package org.olcbox.app.vpn

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import org.olcbox.app.vpn.service.OlcboxVpnActions
import org.olcbox.app.vpn.service.OlcboxVpnState

/** Process-local arming. Deliberately never resurrect after user/system force-stop. */
internal object SmartConnectionControl334 {
    const val ACTION_PARK = "org.olcbox.app.internal.SMART_PARK_334"
    const val ACTION_ARM = "org.olcbox.app.internal.SMART_ARM_334"
    private val armed = MutableStateFlow(false)
    val enabled = armed.asStateFlow()
    private val parking = MutableStateFlow(false)
    val parkPending = parking.asStateFlow()

    fun arm(context: Context): Boolean {
        if (!AutomationControl.vpnAllowed(context)) return false
        return try {
            ContextCompat.startForegroundService(context.applicationContext,
                Intent(context, SmartConnectionService334::class.java).setAction(ACTION_ARM))
            true
        } catch (_: RuntimeException) { false }
    }

    fun setRunning(value: Boolean) { armed.value = value }
    fun disarm(context: Context) {
        armed.value = false
        context.stopService(Intent(context, SmartConnectionService334::class.java))
    }

    fun park(context: Context): Boolean {
        if (parking.value) return true
        parking.value = true
        return try {
            context.startService(Intent().apply {
                setClassName(context.packageName, OlcboxVpnActions.SERVICE_CLASS_NAME)
                action = ACTION_PARK
            })
            true
        } catch (_: RuntimeException) {
            parking.value = false
            false
        }
    }

    // Only the existing VPN service may acknowledge completion, after teardown.
    fun parkFinished() { parking.value = false }
}

/** User-visible, event-only foreground controller. No socket, TUN, or wake lock. */
class SmartConnectionService334 : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val gate = SmartStartGate334()
    private var observer: SmartNetworkObserver334? = null
    private var network = SmartPhysicalNetwork.Unknown
    private var lastText: String? = null
    private var parkRequested = false
    private var startAccepted = false
    private var startAcceptedAt = 0L
    private var observedStatus: VpnStatus = OlcboxVpnState.status.value
    private var running = false
    private var notificationManager: NotificationManager? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == DISARM) {
            SmartConnectionControl334.disarm(this)
            stopSelf()
            return START_NOT_STICKY
        }
        if (running) {
            if (intent?.action == RETRY) observer?.onForeground()
            return START_NOT_STICKY
        }
        // A stale notification must not silently re-arm a stopped controller.
        if (intent?.action != SmartConnectionControl334.ACTION_ARM) {
            stopSelf()
            return START_NOT_STICKY
        }
        notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 26) {
            notificationManager?.createNotificationChannel(
                NotificationChannel(CHANNEL, "Автоподключение VPN", NotificationManager.IMPORTANCE_LOW))
        }
        try {
            startForeground(ID, notification("Ожидание сети"))
        } catch (_: RuntimeException) {
            stopSelf()
            return START_NOT_STICKY
        }
        running = true
        SmartConnectionControl334.setRunning(true)
        val adapter = SmartNetworkObserver334(this) { snapshot, unlocked ->
            val next = snapshot.selected()
            if (next != network) {
                network = next
                gate.observe(next)
                parkRequested = false
                startAccepted = false
            }
            if (unlocked) {
                // No retry timer: allow one new attempt on a real user event.
                if (startAccepted && SystemClock.elapsedRealtime() - startAcceptedAt >= 15_000L)
                    startAccepted = false
                if (!startAccepted) gate.userPresent()
                if (!SmartConnectionControl334.parkPending.value) parkRequested = false
            }
            reconcile()
        }
        observer = adapter
        if (!adapter.start()) {
            SmartConnectionControl334.disarm(this)
            return START_NOT_STICKY
        }
        scope.launch {
            combine(OlcboxVpnState.status, OlcboxVpnState.systemVpnMode,
                SmartConnectionControl334.parkPending) { _, _, _ -> Unit }.collect {
                val status = OlcboxVpnState.status.value
                if (status != observedStatus) {
                    observedStatus = status
                    startAccepted = false
                }
                if (status is VpnStatus.Disconnected || status is VpnStatus.Error)
                    parkRequested = false
                reconcile()
            }
        }
        return START_NOT_STICKY
    }

    private fun reconcile() {
        if (!running || !SmartConnectionControl334.enabled.value) return
        val mode = OlcboxVpnState.systemVpnMode.value
        if (mode?.alwaysOn == true || mode?.lockdown == true) {
            // Do not compete with Android's own persistent VPN.
            SmartConnectionControl334.disarm(this)
            return
        }
        if (SmartConnectionControl334.parkPending.value) {
            show("Остановка VPN")
            return
        }
        val state = when (OlcboxVpnState.status.value) {
            VpnStatus.Disconnected -> SmartTunnelState.Down
            VpnStatus.Connecting, VpnStatus.Reconnecting -> SmartTunnelState.Starting
            VpnStatus.Connected -> SmartTunnelState.Up
            VpnStatus.Stopping -> SmartTunnelState.Stopping
            is VpnStatus.Error -> SmartTunnelState.Failed
        }
        val step = SmartConnection334.decide(true, false, network, state,
            AutomationControl.vpnAllowed(this), gate.mayStart() && !startAccepted)
        when (step) {
            SmartDecision.Park -> if (!parkRequested) {
                parkRequested = true
                if (!SmartConnectionControl334.park(this)) {
                    show("Не удалось остановить VPN · повторите вручную")
                    return
                }
            }
            SmartDecision.Start -> {
                gate.markAttempt()
                startAccepted = AutomationControl.startTunnel(this)
                startAcceptedAt = SystemClock.elapsedRealtime()
                show(if (startAccepted) "Подключение по мобильной сети" else "Нажмите для подключения")
                return
            }
            SmartDecision.NeedsConsent -> { show("Откройте Обходус для разрешения VPN"); return }
            SmartDecision.Nothing -> Unit
        }
        show(when {
            network == SmartPhysicalNetwork.Wifi && state == SmartTunnelState.Down -> "Wi-Fi · VPN выключен"
            state == SmartTunnelState.Up -> "VPN активен"
            state == SmartTunnelState.Starting || startAccepted -> "Подключение VPN"
            network == SmartPhysicalNetwork.Cellular -> "Нажмите для подключения"
            else -> "Ожидание сети"
        })
    }

    private fun show(text: String) {
        if (lastText == text) return
        lastText = text
        runCatching { notificationManager?.notify(ID, notification(text)) }
    }

    private fun notification(text: String): Notification {
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL)
            else { @Suppress("DEPRECATION") Notification.Builder(this) }
        val retry = PendingIntent.getService(this, 3341,
            Intent(this, SmartConnectionService334::class.java).setAction(RETRY),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val off = PendingIntent.getService(this, 3342,
            Intent(this, SmartConnectionService334::class.java).setAction(DISARM),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        builder.setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle("Обходус · Автоподключение")
            .setContentText(text).setOngoing(true).setOnlyAlertOnce(true)
            .setContentIntent(retry)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_play, "Подключить", retry).build())
            .addAction(Notification.Action.Builder(android.R.drawable.ic_menu_close_clear_cancel, "Выключить", off).build())
        return builder.build()
    }

    override fun onDestroy() {
        running = false
        observer?.close()
        observer = null
        scope.cancel()
        SmartConnectionControl334.setRunning(false)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) stopForeground(STOP_FOREGROUND_REMOVE)
        else { @Suppress("DEPRECATION") stopForeground(true) }
        super.onDestroy()
    }

    companion object {
        private const val CHANNEL = "obhodus_smart_connection"
        private const val ID = 33401
        private const val DISARM = "org.olcbox.app.internal.SMART_OFF_334"
        private const val RETRY = "org.olcbox.app.internal.SMART_RETRY_334"
    }
}
