package org.olcbox.app.vpn

import android.content.Context
import android.content.ClipboardManager
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.clickable
import androidx.compose.foundation.background
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.text.font.FontWeight
import org.olcbox.app.ui.icons.ObhodusPdfIcons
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
import org.olcbox.app.ui.theme.ObhodusChoiceIndicator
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
internal fun ReserveCard338(base: LocationConfig, enabled: Boolean, expanded: Boolean, onOpen: () -> Unit, onClose: () -> Unit) {
    val profile = remember(base) { base.normalized() }
    if (!ReservePlan338.eligible(profile)) return
    val context = LocalContext.current
    val store = remember(context, profile) { ReserveSettings338(context, profile) }
    var rooms by remember(store) { mutableStateOf(store.rooms()) }
    var mode by remember(store) { mutableStateOf(store.mode) }
    var message by remember(store) { mutableStateOf<String?>(null) }
    var invalid by remember(store) { mutableStateOf(false) }
    val scheme = MaterialTheme.colorScheme
    val status by org.olcbox.app.vpn.service.OlcboxVpnState.status.collectAsState()
    val active = if (status is org.olcbox.app.vpn.VpnStatus.Connected)
        org.olcbox.app.vpn.service.OlcboxVpnState.activeLocation
            ?.takeIf { it.key == profile.key }
            ?.bypassProvider?.let { transportTitles[it] }
    else null

    Row(
        Modifier.fillMaxWidth().clickable(enabled = enabled, role = Role.Button, onClick = onOpen)
            .padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)
            .heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val dark = scheme.background.luminance() <= .5f
        val badge = if (dark) Color(0xFF3C4B66) else Color(0xFFDCE6FC)
        val ink = if (dark) Color(0xFFCFDDFA) else Color(0xFF415B8D)
        Box(Modifier.size(40.dp).clip(RoundedCornerShape(10.dp)).background(badge),
            contentAlignment = Alignment.Center) {
            Icon(ObhodusPdfIcons.Globe, null, tint = ink, modifier = Modifier.size(24.dp))
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text("Способ подключения",
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold), color = scheme.onSurface)
            Text(active?.let { "Подключено · $it" } ?: if (rooms.isEmpty()) "МТС Линк" else transportTitles.getValue(mode),
                style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
        }
    }

    if (expanded) Dialog(onDismissRequest = onClose,
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = true)) {
        Surface(modifier = Modifier.fillMaxSize(), color = scheme.background) {
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("Способ подключения", modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold), color = scheme.onSurface)
                    IconButton(onClick = onClose, modifier = Modifier.size(48.dp)) {
                        Icon(ObhodusPdfIcons.Close, "Закрыть", tint = scheme.onSurface, modifier = Modifier.size(24.dp))
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Резервные комнаты", style = MaterialTheme.typography.titleSmall, color = scheme.onSurface)
                    Text("Вставьте ключ или ссылку на комнату.",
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
                                ?.takeIf { it.length <= 1024 }?.toString()
                        }.getOrNull().orEmpty()
                        val room = ReservePlan338.roomFromClipboard(raw, profile.key)
                        val provider = room?.let(ReservePlan338::provider)
                        if (provider == null || room == null) {
                            invalid = true
                            message = "Ключ или ссылка не подходят к текущему подключению."
                        } else {
                            val replaced = provider in rooms
                            store.save(provider, room)
                            rooms = store.rooms()
                            mode = store.mode
                            invalid = false
                            message = if (replaced) "Ссылка заменена · ${transportTitles.getValue(provider)}"
                                else "Комната добавлена · ${transportTitles.getValue(provider)}"
                        }
                    },
                ) { Text("Вставить ключ или ссылку") }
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
                                ObhodusChoiceIndicator(selected = selected, enabled = enabled)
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
                if (rooms.isNotEmpty()) Text("Применится при следующем подключении.",
                    style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                else Text("МТС Линк остаётся доступен.", style = MaterialTheme.typography.bodyMedium,
                    color = scheme.onSurfaceVariant)
            }
        }
    }
}
