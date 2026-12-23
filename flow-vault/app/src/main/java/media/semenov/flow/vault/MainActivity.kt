package media.semenov.flow.vault

import android.content.*
import android.os.*
import android.view.WindowManager
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.biometric.BiometricManager.Authenticators.*
import androidx.biometric.BiometricPrompt
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.fragment.app.FragmentActivity
import media.semenov.flow.kit.FlowTheme
import java.security.SecureRandom
import java.util.UUID
import java.time.LocalDate
import java.time.LocalDateTime
import androidx.compose.animation.animateContentSize
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.activity.compose.BackHandler
import androidx.compose.ui.res.painterResource
import kotlinx.coroutines.delay
import java.net.URI
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import androidx.compose.foundation.lazy.itemsIndexed
import media.semenov.flow.kit.FlowOrange

private val categories = listOf("API-ключи", "Пароли", "Telegram", "SSH", "VPN", "Заметки", "Прочее")

private val templates = mapOf(
    "OpenAI" to ("API-ключи" to listOf("Organization ID")), "Claude" to ("API-ключи" to emptyList()),
    "Gemini" to ("API-ключи" to listOf("Project ID")), "GitHub" to ("API-ключи" to listOf("Логин")),
    "Telegram" to ("Telegram" to listOf("API ID")), "VPS" to ("Пароли" to listOf("Хост", "Логин")),
    "SSH" to ("SSH" to listOf("Хост", "Пассфраза")), "VPN" to ("VPN" to listOf("Сервер")),
    "Своя" to ("Прочее" to emptyList<String>()))

private fun validDate(s: String) = s.isEmpty() || runCatching { LocalDate.parse(s) }.isSuccess
private fun validWebsite(s: String) = s.isBlank() || runCatching {
    val uri = URI(s.trim())
    uri.scheme?.lowercase() in listOf("https", "http") && !uri.host.isNullOrBlank() && uri.userInfo == null
}.getOrDefault(false)

private fun dateLabel(s: String): String = if (s.isBlank()) "Не указано" else runCatching {
    Instant.parse(s).atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("dd.MM.yyyy, HH:mm"))
}.getOrDefault("Не указано")

class MainActivity : FragmentActivity() {
    private val vault by lazy { Vault(applicationContext) }
    private var items by mutableStateOf<List<Item>?>(null)
    private var error by mutableStateOf("")

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        enableEdgeToEdge()
        setContent {
            FlowTheme {
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    Column(Modifier.safeDrawingPadding().padding(horizontal = 18.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        VaultHeader()
                        if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error, fontSize = 13.sp)
                        items?.let { Home(it) } ?: LockedCard(::unlock)
                    }
                }
            }
        }
    }

    private var tab by mutableStateOf(0)
    private var pending: ByteArray? = null
    private var incoming by mutableStateOf<ByteArray?>(null)
    private var stoppedAt = 0L
    private val prefs by lazy { getSharedPreferences("settings", MODE_PRIVATE) }

    private val exporter = registerForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val data = pending; pending = null
        if (uri != null && data != null) error = runCatching { contentResolver.openOutputStream(uri, "wt")!!.use { it.write(data) } }
            .fold({ "Копия сохранена" }, { "Не удалось записать копию" })
    }
    private val importer = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) runCatching {
            contentResolver.openInputStream(uri)!!.use { input ->
                val bytes = input.readNBytesCompat(5_000_000)
                incoming = bytes
            }
        }.onFailure { error = "Не удалось прочитать файл (предел 5 МБ)" }
    }

    private fun java.io.InputStream.readNBytesCompat(limit: Int): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        while (true) {
            val n = read(buffer)
            if (n < 0) return out.toByteArray()
            out.write(buffer, 0, n)
            require(out.size() <= limit)
        }
    }

    private fun timeout() = prefs.getInt("timeout", 0)
    override fun onStop() {
        super.onStop()
        stoppedAt = SystemClock.elapsedRealtime()
        if (timeout() == 0) items = null
        else Handler(Looper.getMainLooper()).postDelayed({
            if (stoppedAt != 0L && SystemClock.elapsedRealtime() - stoppedAt >= timeout() * 1000L) items = null
        }, timeout() * 1000L)
    }
    override fun onStart() {
        super.onStart()
        if (stoppedAt != 0L && SystemClock.elapsedRealtime() - stoppedAt >= timeout() * 1000L) items = null
        stoppedAt = 0L
    }

    private fun unlock() {
        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                runCatching { vault.load() }
                    .onSuccess { items = it; error = "" }
                    .onFailure { error = "Не удалось открыть хранилище. Файл не изменён." }
            }
            override fun onAuthenticationError(code: Int, message: CharSequence) { error = message.toString() }
        }
        val info = BiometricPrompt.PromptInfo.Builder().setTitle("Вход в Flow Vault")
            .setAllowedAuthenticators(BIOMETRIC_STRONG or DEVICE_CREDENTIAL).build()
        BiometricPrompt(this, mainExecutor, callback).authenticate(info)
    }

    private fun commit(next: List<Item>): Boolean = runCatching { vault.save(next) }
        .onSuccess {
            val before = items?.size ?: 0
            log(if (next.size > before) "Добавление" else if (next.size < before) "Удаление" else "Изменение")
            items = next; error = ""
        }
        .onFailure {
            error = "Не сохранено. Подтвердите вход и повторите; нужна блокировка экрана."
            if (it is android.security.keystore.UserNotAuthenticatedException) unlock()
        }
        .isSuccess

    private fun log(action: String) {
        val line = "${LocalDateTime.now().withNano(0).toString().replace('T', ' ')}  $action"
        val old = prefs.getString("history", "")!!.lines().filter { it.isNotEmpty() }
        prefs.edit().putString("history", (listOf(line) + old).take(50).joinToString("\n")).apply()
    }

    @Composable
    private fun ColumnScope.Home(all: List<Item>) {
        var query by remember { mutableStateOf("") }
        var edit by remember { mutableStateOf<Item?>(null) }
        var remove by remember { mutableStateOf<Item?>(null) }
        var detailId by remember { mutableStateOf<String?>(null) }
        var category by remember { mutableStateOf("Все") }
        var byDate by remember { mutableStateOf(false) }
        val selectedItem = detailId?.let { id -> all.firstOrNull { it.id == id } }
        if (selectedItem != null) {
            BackHandler { detailId = null }
            VaultDetailsScreen(
                item = selectedItem,
                onClose = { detailId = null },
                onCopy = ::copy,
                onFavorite = { commit(all.map { if (it.id == selectedItem.id) it.copy(favorite = !it.favorite) else it }) },
                onEdit = { detailId = null; edit = selectedItem }
            )
            return
        }
        if (tab == 2) Settings(all) else {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                VaultMetric("Секретов", all.size, "key", Modifier.weight(1f))
                VaultMetric("Избранное", all.count { it.favorite }, "star", Modifier.weight(1f))
            }
            val soon = all.count { it.expires.isNotEmpty() && validDate(it.expires) && LocalDate.parse(it.expires) <= LocalDate.now().plusDays(14) }
            if (soon > 0) Text("Истекают или истекли: $soon", color = MaterialTheme.colorScheme.error, fontSize = 13.sp)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                VaultIcon("link", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 16)
                Text("Orbit: домашний сервер не подключён", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            VaultSearch(query) { query = it }
            LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                item { VaultChip("По сроку", byDate) { byDate = !byDate } }
                items(listOf("Все") + categories) { name -> VaultChip(name, category == name) { category = name } }
            }
        }
        if (tab != 2) LazyColumn(Modifier.weight(1f).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(0.dp)) {
            val filtered = all.filter { (it.title.contains(query, true) || it.tags.contains(query, true)) && (tab != 1 || it.favorite) && (category == "Все" || it.category == category) }.sortedBy { if (byDate) it.expires.ifEmpty { "9999" } else it.title.lowercase() }
            if (filtered.isEmpty()) item {
                Column(Modifier.fillMaxWidth().padding(vertical = 32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    VaultIcon("key", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 28)
                    Text(if (all.isEmpty()) "Пока нет записей" else "Ничего не найдено", fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            itemsIndexed(filtered, key = { _, item -> item.id }) { index, item ->
                val first = index == 0
                val last = index == filtered.lastIndex
                Surface(
                    onClick = { detailId = item.id },
                    modifier = Modifier.fillMaxWidth().animateContentSize(),
                    shape = RoundedCornerShape(
                        topStart = if (first) 22.dp else 0.dp, topEnd = if (first) 22.dp else 0.dp,
                        bottomStart = if (last) 22.dp else 0.dp, bottomEnd = if (last) 22.dp else 0.dp
                    ),
                    color = MaterialTheme.colorScheme.surface
                ) {
                    Column {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 13.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            VaultServiceGlyph(item, size = 40)
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text(item.title, modifier = Modifier.weight(1f, fill = false), fontSize = 16.sp, fontWeight = FontWeight.Medium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                    if (item.favorite) VaultIcon("star-filled", tint = FlowOrange, size = 14)
                                }
                                Text(item.category, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                if (item.expires.isNotEmpty()) Text("До ${item.expires}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            VaultIcon("chevron", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 17)
                        }
                        if (!last) HorizontalDivider(modifier = Modifier.padding(start = 64.dp, end = 12.dp), color = MaterialTheme.colorScheme.outlineVariant)
                    }
                }
            }
        }
        Box(Modifier.fillMaxWidth().padding(top = 2.dp, bottom = 4.dp), contentAlignment = Alignment.Center) {
            Surface(
                modifier = Modifier.widthIn(max = 264.dp).fillMaxWidth(),
                shape = RoundedCornerShape(32.dp),
                color = MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
                border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant),
                shadowElevation = 4.dp
            ) {
                Row(Modifier.padding(horizontal = 6.dp, vertical = 4.dp), horizontalArrangement = Arrangement.spacedBy(3.dp), verticalAlignment = Alignment.CenterVertically) {
                    VaultNav("home", "Главная", tab == 0, Modifier.weight(1f)) { tab = 0 }
                    VaultNav("star", "Избранное", tab == 1, Modifier.weight(1f)) { tab = 1 }
                    VaultNav("plus", "Добавить запись", false, Modifier.weight(1f), accent = true) { edit = Item(UUID.randomUUID().toString(), "", "", "") }
                    VaultNav("settings", "Настройки", tab == 2, Modifier.weight(1f)) { tab = 2 }
                }
            }
        }
        edit?.let { start ->
            var item by remember(start.id) { mutableStateOf(start) }
            AlertDialog(
                onDismissRequest = { edit = null },
                title = { Text(if (all.any { it.id == start.id }) "Изменить запись" else "Новая запись", fontSize = 18.sp, fontWeight = FontWeight.SemiBold) },
                confirmButton = {
                    TextButton({
                        val before = all.firstOrNull { it.id == item.id }
                        val updated = item.copy(website = item.website.trim()).withSaveMetadata(before)
                        if (updated == before) edit = null
                        else {
                            val next = if (before == null) all + updated else all.map { if (it.id == updated.id) updated else it }
                            if (commit(next)) edit = null
                        }
                    }, enabled = item.title.isNotBlank() && item.secret.isNotEmpty() && validDate(item.expires) && validWebsite(item.website)) { Text("Сохранить") }
                },
                dismissButton = { TextButton({ item = item.copy(secret = password()) }) { Text("Сгенерировать") } },
                text = {
                    Column(Modifier.verticalScroll(rememberScrollState())) {
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(categories) { FilterChip(item.category == it, { item = item.copy(category = it) }, { Text(it) }) }
                        }
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(templates.keys.toList()) { name ->
                                FilterChip(item.type == name, {
                                    val (cat, names) = templates.getValue(name)
                                    item = item.copy(type = name, category = cat,
                                        extra = names.associateWith { item.extra[it] ?: "" } + item.extra.filterValues { it.isNotEmpty() })
                                }, { Text(name) })
                            }
                        }
                        OutlinedTextField(item.title, { item = item.copy(title = it) }, label = { Text("Название") })
                        OutlinedTextField(item.secret, { item = item.copy(secret = it) }, label = { Text("Секрет") }, visualTransformation = PasswordVisualTransformation())
                        OutlinedTextField(item.tags, { item = item.copy(tags = it) }, label = { Text("Теги") })
                        OutlinedTextField(item.website, { item = item.copy(website = it) }, label = { Text("Сайт (необязательно)") }, placeholder = { Text("https://example.com") }, singleLine = true, isError = !validWebsite(item.website))
                        item.extra.forEach { (name, value) ->
                            OutlinedTextField(value, { item = item.copy(extra = item.extra + (name to it)) }, label = { Text(name) }, visualTransformation = PasswordVisualTransformation())
                        }
                        var field by remember { mutableStateOf("") }
                        OutlinedTextField(field, { field = it }, label = { Text("Название нового поля") })
                        TextButton({ item = item.copy(extra = item.extra + (field.trim() to "")); field = "" },
                            enabled = field.isNotBlank() && field.trim() !in item.extra) { Text("Добавить поле") }
                        OutlinedTextField(item.expires, { item = item.copy(expires = it.trim()) }, label = { Text("Срок: ГГГГ-ММ-ДД") }, isError = !validDate(item.expires))
                        if (all.any { it.id == start.id }) {
                            Spacer(Modifier.height(8.dp))
                            TextButton({ edit = null; remove = start }, colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error)) {
                                VaultIcon("trash", tint = MaterialTheme.colorScheme.error, size = 18)
                                Spacer(Modifier.width(6.dp))
                                Text("Удалить запись")
                            }
                        }
                    }
                })
        }
        remove?.let { item ->
            AlertDialog(
                onDismissRequest = { remove = null },
                title = { Text("Удалить «${item.title}»?") },
                confirmButton = { TextButton({ commit(all - item); remove = null }) { Text("Удалить") } },
                dismissButton = { TextButton({ remove = null }) { Text("Отмена") } })
        }
    }

    @Composable
    private fun ColumnScope.Settings(all: List<Item>) {
        var pass by remember { mutableStateOf("") }
        var seconds by remember { mutableStateOf(timeout()) }
        Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Настройки", fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            OutlinedButton({ items = null }, modifier = Modifier.fillMaxWidth()) { VaultIcon("lock", size = 18); Spacer(Modifier.width(8.dp)); Text("Заблокировать сейчас") }
            Text("Блокировка после ухода в фон", fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(0 to "Сразу", 30 to "30 с", 60 to "1 мин").forEach { (value, name) ->
                    FilterChip(seconds == value, { seconds = value; prefs.edit().putInt("timeout", value).apply() }, { Text(name) })
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Text("Резервная копия", fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
            OutlinedTextField(pass, { pass = it }, label = { Text("Пароль копии, от 10 символов") }, visualTransformation = PasswordVisualTransformation(), singleLine = true)
            Button({
                pending = Backup.seal(pass.toCharArray(), vault.encode(all))
                exporter.launch("flow-vault.fvb")
            }, enabled = pass.length >= 10) { Text("Экспортировать") }
            OutlinedButton({ importer.launch(arrayOf("*/*")) }) { Text("Выбрать копию") }
            incoming?.let { data ->
                Button({
                    runCatching { vault.decode(Backup.open(pass.toCharArray(), data)) }
                        .onSuccess { restored ->
                            // Существующие записи не перезаписываются.
                            val fresh = restored.distinctBy { it.id }.filter { r -> all.none { it.id == r.id } }
                            if (commit(all + fresh)) { incoming = null; error = "Добавлено записей: ${fresh.size}" }
                        }
                        .onFailure { error = "Неверный пароль или повреждённая копия" }
                }, enabled = pass.isNotEmpty()) { Text("Восстановить из выбранной") }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Text("История действий", fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
            Text(prefs.getString("history", "")!!.ifEmpty { "Пока пусто" }, fontSize = 12.sp)
        }
    }

    private fun password(): String {
        val chars = ('a'..'z') + ('A'..'Z') + ('0'..'9') + "!@#%^&*-_".toList()
        val random = SecureRandom()
        return String(CharArray(24) { chars[random.nextInt(chars.size)] })
    }

    private fun copy(secret: String) {
        val board = getSystemService(ClipboardManager::class.java)
        val label = UUID.randomUUID().toString()
        val clip = ClipData.newPlainText(label, secret)
        if (Build.VERSION.SDK_INT >= 33) clip.description.extras = PersistableBundle().apply { putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true) }
        board.setPrimaryClip(clip)
        window.decorView.performHapticFeedback(android.view.HapticFeedbackConstants.CONFIRM)
        // Чистим только свою запись; в фоне Android может не дать её прочитать.
        Handler(Looper.getMainLooper()).postDelayed({
            if (board.primaryClipDescription?.label == label) board.clearPrimaryClip()
        }, 30_000)
    }
}

@Composable
private fun VaultHeader() {
    Box(Modifier.fillMaxWidth().height(44.dp), contentAlignment = Alignment.Center) {
        Surface(modifier = Modifier.align(Alignment.CenterStart).size(40.dp), shape = CircleShape,
            color = MaterialTheme.colorScheme.surface, border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant)) {
            Box(contentAlignment = Alignment.Center) { VaultIcon("lock", tint = FlowOrange, size = 21) }
        }
        Text("Flow Vault", fontSize = 17.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.3).sp)
        VaultIcon("shield", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 21, modifier = Modifier.align(Alignment.CenterEnd))
    }
}

@Composable
private fun LockedCard(unlock: () -> Unit) {
    Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant)) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(64.dp), contentAlignment = Alignment.Center) {
                VaultIcon("lock", tint = FlowOrange, size = 48)
            }
            Text("Секреты остаются секретами", fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Button(unlock, Modifier.fillMaxWidth().heightIn(min = 46.dp), shape = RoundedCornerShape(24.dp),
                colors = ButtonDefaults.buttonColors(contentColor = Color.White)) {
                Text("Разблокировать", fontSize = 15.sp, fontWeight = FontWeight.Medium)
            }
        }
    }
}

@Composable
private fun VaultMetric(label: String, count: Int, icon: String, modifier: Modifier = Modifier) {
    Surface(modifier, shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant)) {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Text("$count", fontSize = 29.sp, fontWeight = FontWeight.Medium, color = FlowOrange, letterSpacing = (-0.8).sp)
                VaultIcon(icon, tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 23)
            }
            Text(label, fontSize = 14.sp, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun VaultSearch(query: String, onChange: (String) -> Unit) {
    BasicTextField(
        value = query, onValueChange = onChange, singleLine = true,
        modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Поиск" },
        textStyle = TextStyle(color = MaterialTheme.colorScheme.onSurface, fontSize = 15.sp),
        cursorBrush = SolidColor(FlowOrange),
        decorationBox = { inner ->
            Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = RoundedCornerShape(26.dp)) {
                Row(Modifier.fillMaxWidth().heightIn(min = 44.dp).padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    VaultIcon("search", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 19)
                    Box(Modifier.weight(1f)) {
                        if (query.isEmpty()) Text("Поиск", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 15.sp)
                        inner()
                    }
                }
            }
        })
}

@Composable
private fun VaultChip(label: String, selected: Boolean, onClick: () -> Unit) {
    Surface(onClick = onClick, shape = RoundedCornerShape(24.dp),
        color = if (selected) MaterialTheme.colorScheme.surfaceContainerHighest else Color.Transparent) {
        Box(Modifier.heightIn(min = 44.dp).padding(horizontal = 12.dp), contentAlignment = Alignment.Center) {
            Text(label, fontSize = 13.sp, fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                color = if (selected) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun VaultAction(icon: String, label: String, modifier: Modifier, tint: Color = MaterialTheme.colorScheme.onSurfaceVariant, onClick: () -> Unit) {
    Surface(onClick = onClick, modifier = modifier.heightIn(min = 48.dp), shape = RoundedCornerShape(13.dp), color = Color.Transparent) {
        Column(Modifier.padding(horizontal = 2.dp, vertical = 4.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(3.dp)) {
            VaultIcon(icon, tint, 19)
            Text(label, maxLines = 1, overflow = TextOverflow.Ellipsis, fontSize = 11.sp, color = tint, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun VaultServiceGlyph(item: Item, size: Int) {
    val service = (item.type + " " + item.title + " " + item.website).lowercase()
    val onSurface = MaterialTheme.colorScheme.onSurface
    val resource = when {
        "openai" in service || "chatgpt" in service -> R.drawable.svc_openai
        "github" in service -> R.drawable.svc_github
        "telegram" in service -> R.drawable.svc_telegram
        "gemini" in service -> R.drawable.svc_googlegemini
        "claude" in service -> R.drawable.svc_claude
        "anthropic" in service -> R.drawable.svc_anthropic
        else -> null
    }
    val tint = when (resource) {
        R.drawable.svc_telegram -> Color(0xFF229ED9)
        R.drawable.svc_googlegemini -> Color(0xFF4E83FD)
        R.drawable.svc_claude -> Color(0xFFCE785C)
        else -> onSurface
    }
    val words = item.title.trim().split(Regex("\\s+")).filter { it.isNotBlank() }
    val initials = (if (words.size >= 2) words.take(2).map { it.first() }.joinToString("") else words.firstOrNull()?.take(2).orEmpty()).uppercase().ifBlank { "•" }
    Surface(shape = RoundedCornerShape(11.dp), color = MaterialTheme.colorScheme.surfaceVariant, modifier = Modifier.size(size.dp)) {
        Box(contentAlignment = Alignment.Center) {
            if (resource != null) Icon(painterResource(resource), contentDescription = null, modifier = Modifier.size((size * .60).dp), tint = tint)
            else Text(initials, fontSize = (size * .36).sp, fontWeight = FontWeight.SemiBold, color = onSurface)
        }
    }
}

@Composable
private fun ColumnScope.VaultDetailsScreen(item: Item, onClose: () -> Unit, onCopy: (String) -> Unit, onFavorite: () -> Unit, onEdit: () -> Unit) {
    var revealed by remember(item.id) { mutableStateOf(setOf<String>()) }
    var copyTick by remember(item.id) { mutableLongStateOf(0L) }
    var copied by remember(item.id) { mutableStateOf(false) }
    fun activate(key: String, value: String, isSecret: Boolean = true) {
        if (isSecret) revealed = revealed + key
        onCopy(value)
        copied = true
        copyTick++
    }
    LaunchedEffect(copyTick) {
        if (copyTick > 0) {
            delay(1800)
            copied = false
            delay(28200)
            revealed = emptySet()
        }
    }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
        TextButton(onClose, modifier = Modifier.heightIn(min = 48.dp)) {
            VaultIcon("back", tint = MaterialTheme.colorScheme.onSurface, size = 20)
            Spacer(Modifier.width(4.dp))
            Text("Назад", color = MaterialTheme.colorScheme.onSurface, fontSize = 14.sp)
        }
        TextButton(onEdit, modifier = Modifier.heightIn(min = 48.dp)) {
            Text("Изменить", color = FlowOrange, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
        }
    }
    Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            VaultServiceGlyph(item, size = 58)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(item.title, fontSize = 24.sp, fontWeight = FontWeight.SemiBold)
                Text(item.category, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 14.sp)
            }
            IconButton(onFavorite, modifier = Modifier.size(48.dp).semantics { contentDescription = if (item.favorite) "Убрать из избранного" else "Добавить в избранное" }) {
                VaultIcon(if (item.favorite) "star-filled" else "star", tint = if (item.favorite) FlowOrange else MaterialTheme.colorScheme.onSurfaceVariant, size = 23)
            }
        }
        if (item.tags.isNotBlank()) Text(item.tags, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (item.expires.isNotEmpty()) Text("Действует до ${item.expires}", fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Surface(shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface,
            border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant)) {
            Column {
                VaultSecretField(if (item.category == "Пароли") "Пароль" else "Секрет", item.secret, "main" in revealed) { activate("main", item.secret) }
                item.extra.filterValues { it.isNotEmpty() }.forEach { (name, value) ->
                    val id = "field:$name"
                    HorizontalDivider(modifier = Modifier.padding(horizontal = 14.dp), color = MaterialTheme.colorScheme.outlineVariant)
                    VaultSecretField(name, value, id in revealed) { activate(id, value) }
                }
                if (item.website.isNotBlank()) {
                    HorizontalDivider(modifier = Modifier.padding(horizontal = 14.dp), color = MaterialTheme.colorScheme.outlineVariant)
                    VaultSecretField("Сайт", item.website, true) { activate("site", item.website, false) }
                }
            }
        }
        Text(if (copied) "Скопировано" else "Нажмите на поле, чтобы раскрыть и скопировать", fontSize = 12.sp,
            color = if (copied) FlowOrange else MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(horizontal = 4.dp))
        Surface(shape = RoundedCornerShape(22.dp), color = MaterialTheme.colorScheme.surface,
            border = BorderStroke(0.75.dp, MaterialTheme.colorScheme.outlineVariant)) {
            Column {
                VaultMetaRow("Создано", dateLabel(item.createdAt))
                HorizontalDivider(modifier = Modifier.padding(horizontal = 14.dp), color = MaterialTheme.colorScheme.outlineVariant)
                VaultMetaRow("Изменено", dateLabel(item.modifiedAt))
            }
        }
    }
}

@Composable
private fun VaultMetaRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, modifier = Modifier.weight(1f), fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun VaultSecretField(label: String, value: String, revealed: Boolean, onActivate: () -> Unit) {
    Surface(onClick = onActivate, modifier = Modifier.fillMaxWidth().semantics { contentDescription = if (revealed) "Копировать: $label" else "Раскрыть и скопировать: $label" }, color = MaterialTheme.colorScheme.surface) {
        Column(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(horizontal = 14.dp, vertical = 11.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(if (revealed) value else "••••••••", fontSize = 16.sp, letterSpacing = if (revealed) 0.sp else 1.sp)
        }
    }
}

@Composable
private fun VaultNav(icon: String, label: String, selected: Boolean, modifier: Modifier, accent: Boolean = false, onClick: () -> Unit) {
    Surface(onClick = onClick, modifier = modifier.height(44.dp).semantics { contentDescription = label },
        shape = RoundedCornerShape(26.dp), color = when { accent -> FlowOrange.copy(alpha = 0.14f); selected -> MaterialTheme.colorScheme.surfaceContainerHighest; else -> Color.Transparent }) {
        Box(contentAlignment = Alignment.Center) {
            VaultIcon(icon, tint = when { accent -> FlowOrange; selected -> MaterialTheme.colorScheme.onSurface; else -> MaterialTheme.colorScheme.onSurfaceVariant }, size = 22)
        }
    }
}

@Composable
private fun VaultIcon(name: String, tint: Color = MaterialTheme.colorScheme.onSurface, size: Int = 22, modifier: Modifier = Modifier) {
    val vector = remember(name) {
        ImageVector.Builder(name = name, defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f).apply {
            path(fill = if (name == "star-filled") SolidColor(Color.Black) else null, stroke = SolidColor(Color.Black),
                strokeLineWidth = 1.8f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round) {
                when (name) {
                    "home" -> { moveTo(3f, 10.5f); lineTo(12f, 3f); lineTo(21f, 10.5f); moveTo(5f, 9.5f); lineTo(5f, 21f); lineTo(10f, 21f); lineTo(10f, 15f); lineTo(14f, 15f); lineTo(14f, 21f); lineTo(19f, 21f); lineTo(19f, 9.5f) }
                    "star", "star-filled" -> { moveTo(12f, 3f); lineTo(14.8f, 8.7f); lineTo(21.3f, 9.7f); lineTo(16.7f, 14.3f); lineTo(17.8f, 20.7f); lineTo(12f, 17.7f); lineTo(6.2f, 20.7f); lineTo(7.3f, 14.3f); lineTo(2.7f, 9.7f); lineTo(9.2f, 8.7f); close() }
                    "plus" -> { moveTo(12f, 5f); lineTo(12f, 19f); moveTo(5f, 12f); lineTo(19f, 12f) }
                    "chevron" -> { moveTo(9f, 5f); lineTo(16f, 12f); lineTo(9f, 19f) }
                    "back" -> { moveTo(15f, 5f); lineTo(8f, 12f); lineTo(15f, 19f) }
                    "plane" -> { moveTo(3f, 10.5f); lineTo(21f, 3f); lineTo(17f, 21f); lineTo(10f, 15.5f); close(); moveTo(10f, 15.5f); lineTo(16.5f, 8f) }
                    "sparkle" -> { moveTo(12f, 2.5f); curveTo(13.5f, 8f, 16f, 10.5f, 21.5f, 12f); curveTo(16f, 13.5f, 13.5f, 16f, 12f, 21.5f); curveTo(10.5f, 16f, 8f, 13.5f, 2.5f, 12f); curveTo(8f, 10.5f, 10.5f, 8f, 12f, 2.5f); close() }
                    "settings" -> {
                        moveTo(10f, 3f); lineTo(14f, 3f); lineTo(14.7f, 5.6f); lineTo(17f, 6.9f); lineTo(19.6f, 6.2f); lineTo(21.6f, 9.7f); lineTo(19.7f, 11.6f); lineTo(19.7f, 12.4f); lineTo(21.6f, 14.3f); lineTo(19.6f, 17.8f); lineTo(17f, 17.1f); lineTo(14.7f, 18.4f); lineTo(14f, 21f); lineTo(10f, 21f); lineTo(9.3f, 18.4f); lineTo(7f, 17.1f); lineTo(4.4f, 17.8f); lineTo(2.4f, 14.3f); lineTo(4.3f, 12.4f); lineTo(4.3f, 11.6f); lineTo(2.4f, 9.7f); lineTo(4.4f, 6.2f); lineTo(7f, 6.9f); lineTo(9.3f, 5.6f); close()
                        moveTo(15f, 12f); curveTo(15f, 16f, 9f, 16f, 9f, 12f); curveTo(9f, 8f, 15f, 8f, 15f, 12f); close()
                    }
                    "copy" -> { moveTo(8f, 7f); lineTo(20f, 7f); lineTo(20f, 21f); lineTo(8f, 21f); close(); moveTo(16f, 7f); lineTo(16f, 3f); lineTo(4f, 3f); lineTo(4f, 17f); lineTo(8f, 17f) }
                    "eye", "eye-off" -> {
                        moveTo(2f, 12f); curveTo(7f, 4f,17f,4f,22f,12f); curveTo(17f,20f,7f,20f,2f,12f); close()
                        moveTo(15f,12f); curveTo(15f,16f,9f,16f,9f,12f); curveTo(9f,8f,15f,8f,15f,12f); close()
                        if (name == "eye-off") { moveTo(3f,3f); lineTo(21f,21f) }
                    }
                    "edit" -> { moveTo(4f,20f); lineTo(8f,19f); lineTo(20f,7f); lineTo(16f,3f); lineTo(4f,15f); close(); moveTo(13.5f,5.5f); lineTo(18.5f,10.5f) }
                    "trash" -> { moveTo(4f,6f); lineTo(20f,6f); moveTo(9f,6f); lineTo(9f,3f); lineTo(15f,3f); lineTo(15f,6f); moveTo(6f,6f); lineTo(7.5f,21f); lineTo(16.5f,21f); lineTo(18f,6f); moveTo(10f,10f); lineTo(10.5f,17f); moveTo(14f,10f); lineTo(13.5f,17f) }
                    "key" -> { moveTo(14.5f,10.5f); curveTo(17.5f,7f,14.5f,2.7f,10f,3.8f); curveTo(6f,4.7f,5.3f,9.3f,8f,12f); lineTo(2.5f,17.5f); lineTo(2.5f,21f); lineTo(6f,21f); lineTo(6f,18f); lineTo(9f,18f); lineTo(12.5f,14.5f); curveTo(15.5f,14.5f,17f,12f,14.5f,10.5f); close(); moveTo(12f,6.6f); lineTo(12.2f,6.6f) }
                    "lock" -> { moveTo(6f,10f); lineTo(18f,10f); curveTo(19.5f,10f,20f,11f,20f,12f); lineTo(20f,19f); curveTo(20f,20.5f,19f,21f,18f,21f); lineTo(6f,21f); curveTo(4.5f,21f,4f,20.5f,4f,19f); lineTo(4f,12f); curveTo(4f,10.5f,5f,10f,6f,10f); close(); moveTo(8f,10f); lineTo(8f,7f); curveTo(8f,1.7f,16f,1.7f,16f,7f); lineTo(16f,10f); moveTo(12f,14f); lineTo(12f,17f) }
                    "shield" -> { moveTo(12f,3f); lineTo(20f,6f); lineTo(20f,11f); curveTo(20f,16f,17f,19f,12f,22f); curveTo(7f,19f,4f,16f,4f,11f); lineTo(4f,6f); close(); moveTo(8.5f,12f); lineTo(11f,14.5f); lineTo(16f,9.5f) }
                    "search" -> { moveTo(17f,10f); curveTo(17f,19f,3f,19f,3f,10f); curveTo(3f,1f,17f,1f,17f,10f); close(); moveTo(15.2f,15.2f); lineTo(21f,21f) }
                    "link" -> { moveTo(9f,15f); lineTo(15f,9f); moveTo(7.5f,13.5f); lineTo(5.5f,15.5f); curveTo(2f,19f,5f,22f,8.5f,18.5f); lineTo(12f,15f); moveTo(12f,9f); lineTo(15.5f,5.5f); curveTo(19f,2f,22f,5f,18.5f,8.5f); lineTo(16.5f,10.5f) }
                }
            }
        }.build()
    }
    Icon(vector, contentDescription = null, modifier = modifier.size(size.dp), tint = tint)
}
