package org.olcbox.app.vpn

import android.content.Context
import android.content.ClipboardManager
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import org.olcbox.app.data.model.LocationConfig
import org.olcbox.app.ui.theme.ObhodusInk
import org.olcbox.app.ui.theme.ObhodusLime
import org.olcbox.app.ui.theme.obhodusControlAccent
import org.olcbox.app.ui.theme.obhodusActionGreen
import java.security.MessageDigest

internal class ReserveSettings338(context: Context, base: LocationConfig) {
    // No copy of the key. Room preferences belong only to this key AND this
    // MTS room. Importing another server cannot silently inherit a backup.
    private val id = MessageDigest.getInstance("SHA-256")
        .digest((base.key.lowercase() + "|" + base.id).toByteArray())
        .joinToString("") { "%02x".format(it.toInt() and 255) }
    private val prefs = context.getSharedPreferences("reserve338_" + id, Context.MODE_PRIVATE)
    val mode get() = ReservePlan338.availableMode(prefs.getString("mode", "auto"), rooms())
    fun rooms(): Map<String, String> = listOf("ktalk", "dion").mapNotNull { provider ->
        prefs.getString(provider, null)?.takeIf { ReservePlan338.provider(it) == provider }?.let { provider to it }
    }.toMap()
    fun choose(value: String) = prefs.edit().putString("mode", ReservePlan338.availableMode(value, rooms())).apply()
    fun save(provider: String, room: String) {
        require(ReservePlan338.provider(room) == provider)
        // A replacement or an additional room must not silently change the chosen mode.
        prefs.edit().putString(provider, room).apply()
    }
    fun remove(provider: String) {
        val edit = prefs.edit().remove(provider)
        if (mode == provider) edit.putString("mode", ReservePlan338.AUTO)
        edit.apply()
    }
}

private val transportTitles = linkedMapOf(
    ReservePlan338.AUTO to "Автоматически",
    ReservePlan338.MTS to "МТС Линк",
    ReservePlan338.TALK to "Контур.Толк",
    ReservePlan338.DION to "DION",
)

@Composable
internal fun ReserveCard338(base: LocationConfig, enabled: Boolean) {
    val profile = remember(base) { base.normalized() }
    if (!ReservePlan338.eligible(profile)) return
    val context = LocalContext.current
    val store = remember(context, profile) { ReserveSettings338(context, profile) }
    var rooms by remember(store) { mutableStateOf(store.rooms()) }
    var mode by remember(store) { mutableStateOf(store.mode) }
    var expanded by remember(store) { mutableStateOf(false) }
    var message by remember(store) { mutableStateOf<String?>(null) }
    var invalid by remember(store) { mutableStateOf(false) }
    val scheme = MaterialTheme.colorScheme
    val status by org.olcbox.app.vpn.service.OlcboxVpnState.status.collectAsState()
    val active = if (status is org.olcbox.app.vpn.VpnStatus.Connected)
        org.olcbox.app.vpn.service.OlcboxVpnState.activeLocation
            ?.takeIf { it.key == profile.key }
            ?.bypassProvider?.let { transportTitles[it] }
    else null

    Surface(
        modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
        shape = RoundedCornerShape(20.dp),
        color = scheme.surfaceContainerLow,
    ) {
        Column(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Способ подключения", style = MaterialTheme.typography.titleMedium, color = scheme.onSurface)
                    Text(
                        active?.let { "Подключено · $it" }
                            ?: if (rooms.isEmpty()) "МТС Линк" else "Выбрано · ${transportTitles.getValue(mode)}",
                        style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant,
                    )
                }
                TextButton(
                    onClick = { expanded = !expanded; message = null },
                    enabled = enabled,
                    modifier = Modifier.heightIn(min = 48.dp),
                    colors = ButtonDefaults.textButtonColors(contentColor = obhodusActionGreen()),
                ) { Text(if (expanded) "Готово" else "Настроить") }
            }
            if (expanded) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Резервные комнаты", style = MaterialTheme.typography.titleSmall, color = scheme.onSurface)
                    Text("Вставьте ссылку на подключённую комнату.",
                        style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                }
                Button(
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = ObhodusLime, contentColor = ObhodusInk),
                    enabled = enabled,
                    onClick = {
                        val raw = runCatching {
                            val clip = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            clip.primaryClip?.takeIf { it.itemCount == 1 }?.getItemAt(0)?.text
                                ?.takeIf { it.length <= 320 }?.toString()
                        }.getOrNull()?.trim()?.removeSuffix("/").orEmpty()
                        val provider = ReservePlan338.provider(raw)
                        if (provider == null) {
                            invalid = true
                            message = "В буфере нет действительной HTTPS-ссылки на комнату Толка или DION."
                        } else {
                            val replaced = provider in rooms
                            store.save(provider, raw)
                            rooms = store.rooms()
                            mode = store.mode
                            invalid = false
                            message = if (replaced) "Ссылка заменена · ${transportTitles.getValue(provider)}"
                                else "Комната добавлена · ${transportTitles.getValue(provider)}"
                        }
                    },
                ) { Text("Вставить ссылку на комнату") }
                message?.let {
                    Text(it, style = MaterialTheme.typography.bodyMedium,
                        color = if (invalid) scheme.error else scheme.onSurfaceVariant)
                }
                if (rooms.isNotEmpty()) {
                Text("Подключаться через", style = MaterialTheme.typography.titleSmall, color = scheme.onSurface)
                Column(Modifier.selectableGroup()) {
                    for ((key, title) in transportTitles) {
                        if (key == ReservePlan338.AUTO && rooms.isEmpty()) continue
                        if (key != ReservePlan338.AUTO && key != ReservePlan338.MTS && key !in rooms) continue
                        val selected = if (rooms.isEmpty()) key == ReservePlan338.MTS else key == mode
                        Row(
                            Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Row(
                                modifier = Modifier.weight(1f).heightIn(min = 48.dp).selectable(
                                    selected = selected, enabled = enabled, role = Role.RadioButton,
                                    onClick = {
                                        store.choose(key)
                                        mode = store.mode
                                        message = null
                                    },
                                ),
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                RadioButton(
                                    selected = selected, onClick = null, enabled = enabled,
                                    colors = RadioButtonDefaults.colors(selectedColor = obhodusControlAccent()),
                                )
                                Text(title, modifier = Modifier.weight(1f), color = scheme.onSurface,
                                    style = MaterialTheme.typography.bodyLarge)
                            }
                            if (key in rooms) TextButton(
                                enabled = enabled,
                                modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = "Убрать $title" },
                                colors = ButtonDefaults.textButtonColors(contentColor = scheme.error),
                                onClick = {
                                    store.remove(key)
                                    rooms = store.rooms()
                                    mode = store.mode
                                    message = null
                                },
                            ) { Text("Убрать") }
                        }
                    }
                }
                }
                val priority = listOf(ReservePlan338.TALK, ReservePlan338.DION)
                    .filter { it in rooms }.joinToString(" → ") { transportTitles.getValue(it) }
                Text(
                    when {
                        rooms.isEmpty() -> "МТС Линк остаётся доступен."
                        mode == ReservePlan338.AUTO -> "LTE: $priority → МТС Линк.\nWi-Fi: МТС Линк → $priority."
                        else -> "Применится при следующем подключении."
                    },
                    style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant,
                )
            }
        }
    }
}
