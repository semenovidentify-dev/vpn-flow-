package org.olcbox.app.vpn

import android.content.Context
import android.content.ClipboardManager
import android.widget.Toast
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import org.olcbox.app.data.model.LocationConfig
import java.security.MessageDigest

internal class ReserveSettings338(context: Context, base: LocationConfig) {
    // No copy of the key. Room preferences belong only to this key AND this
    // MTS room. Importing another server cannot silently inherit a backup.
    private val id = MessageDigest.getInstance("SHA-256")
        .digest((base.key.lowercase() + "|" + base.id).toByteArray())
        .joinToString("") { "%02x".format(it.toInt() and 255) }
    private val prefs = context.getSharedPreferences("reserve338_" + id, Context.MODE_PRIVATE)
    val mode get() = prefs.getString("mode", "auto") ?: "auto"
    fun rooms(): Map<String, String> = listOf("ktalk", "dion").mapNotNull { provider ->
        prefs.getString(provider, null)?.takeIf { ReservePlan338.provider(it) == provider }?.let { provider to it }
    }.toMap()
    fun choose(value: String) = prefs.edit().putString("mode", value).apply()
    fun save(provider: String, room: String) {
        require(ReservePlan338.provider(room) == provider)
        prefs.edit().putString(provider, room).putString("mode", "auto").apply()
    }
    fun remove(provider: String) {
        val edit = prefs.edit().remove(provider)
        if (mode == provider) edit.putString("mode", "auto")
        edit.apply()
    }
}

@Composable
internal fun ReserveCard338(base: LocationConfig, enabled: Boolean) {
    val profile = base.normalized()
    if (!ReservePlan338.eligible(profile)) return
    val context = LocalContext.current
    val store = remember(context, profile) { ReserveSettings338(context, profile) }
    var rooms by remember(store) { mutableStateOf(store.rooms()) }
    var mode by remember(store) { mutableStateOf(store.mode) }
    var expanded by remember(store) { mutableStateOf(false) }
    val titles = mapOf("auto" to "Авто", "mtslink" to "МТС Линк", "ktalk" to "Контур.Толк", "dion" to "DION")
    val scheme = MaterialTheme.colorScheme
    val status by org.olcbox.app.vpn.service.OlcboxVpnState.status.collectAsState()
    val active = if (status is org.olcbox.app.vpn.VpnStatus.Connected)
        org.olcbox.app.vpn.service.OlcboxVpnState.activeLocation
            ?.takeIf { it.key == profile.key }?.bypassProvider?.let { titles[it] }
    else null
    fun note(message: String) = Toast.makeText(context, message, Toast.LENGTH_LONG).show()
    Spacer(Modifier.height(8.dp))
    Surface(modifier = Modifier.fillMaxWidth(), shape = androidx.compose.foundation.shape.RoundedCornerShape(20.dp),
        color = scheme.surfaceContainerLow, border = androidx.compose.foundation.BorderStroke(1.dp, scheme.outlineVariant)) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Резервные комнаты", style = MaterialTheme.typography.titleMedium, color = scheme.onSurface)
                    Text(if (active != null) "Подключено · $active"
                        else if (rooms.isEmpty()) "Только МТС Линк" else titles[mode] ?: "Авто",
                        style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                }
                TextButton(onClick = { expanded = !expanded }, enabled = enabled) {
                    Text(if (expanded) "Свернуть" else "Настроить", color = scheme.onSurface)
                }
            }
            if (expanded) {
                Text("Скопируйте ссылку на комнату, уже подключённую на сервере. Ключ останется прежним.",
                    style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                TextButton(enabled = enabled, onClick = {
                    val raw = runCatching {
                        val clip = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clip.primaryClip?.takeIf { it.itemCount == 1 }?.getItemAt(0)?.text?.takeIf { it.length <= 320 }?.toString()
                    }.getOrNull()?.trim()?.removeSuffix("/").orEmpty()
                    val provider = ReservePlan338.provider(raw)
                    if (provider == null) {
                        note("Нужна HTTPS-ссылка на комнату Контур.Толк или DION без параметров")
                    } else {
                        store.save(provider, raw)
                        rooms = store.rooms()
                        mode = store.mode
                        note("Комната сохранена. Изменения вступят в силу при подключении")
                    }
                }) { Text("Вставить ссылку на комнату", color = scheme.onSurface) }
                if (rooms.isNotEmpty()) {
                    HorizontalDivider()
                    for ((key, title) in titles) {
                        if (key != "auto" && key != "mtslink" && key !in rooms) continue
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            TextButton(modifier = Modifier.weight(1f), enabled = enabled, onClick = {
                                store.choose(key)
                                mode = key
                            }) {
                                RadioButton(selected = key == mode, onClick = null,
                                    colors = RadioButtonDefaults.colors(selectedColor = scheme.onSurface))
                                Spacer(Modifier.width(10.dp))
                                Text(title, modifier = Modifier.weight(1f), color = scheme.onSurface)
                            }
                            if (key in rooms) TextButton(enabled = enabled, onClick = {
                                store.remove(key)
                                rooms = store.rooms()
                                mode = store.mode
                            }) { Text("Убрать", color = scheme.error) }
                        }
                    }
                    val priority = listOf("ktalk", "dion").filter { it in rooms }.joinToString(" → ") { titles.getValue(it) }
                    Text(if (mode == "auto") "В мобильной сети сначала $priority, затем МТС Линк. На Wi-Fi сначала МТС Линк."
                        else "При следующем подключении будет использован только выбранный сервис.",
                        style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant,
                        modifier = Modifier.padding(bottom = 10.dp))
                }
            }
        }
    }
}
