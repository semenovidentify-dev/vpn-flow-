package media.semenov.flow.vault

import android.content.*
import android.os.*
import android.view.WindowManager
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.biometric.BiometricManager.Authenticators.*
import androidx.biometric.BiometricPrompt
import androidx.compose.foundation.layout.*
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
import media.semenov.flow.kit.FlowOrange

private val categories = listOf("API-ключи", "Пароли", "Telegram", "SSH", "VPN", "Заметки", "Прочее")

private val templates = mapOf(
    "OpenAI" to ("API-ключи" to listOf("Organization ID")), "Claude" to ("API-ключи" to emptyList()),
    "Gemini" to ("API-ключи" to listOf("Project ID")), "GitHub" to ("API-ключи" to listOf("Логин")),
    "Telegram" to ("Telegram" to listOf("API ID")), "VPS" to ("Пароли" to listOf("Хост", "Логин")),
    "SSH" to ("SSH" to listOf("Хост", "Пассфраза")), "VPN" to ("VPN" to listOf("Сервер")),
    "Своя" to ("Прочее" to emptyList<String>()))

private fun validDate(s: String) = s.isEmpty() || runCatching { LocalDate.parse(s) }.isSuccess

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
                    Column(Modifier.safeDrawingPadding().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text("Flow Vault", fontSize = 32.sp)
                        Text("Секреты остаются секретами")
                        if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error)
                        items?.let { Home(it) } ?: Button(::unlock, Modifier.fillMaxWidth()) { Text("Разблокировать") }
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
        var shown by remember { mutableStateOf("") }
        var category by remember { mutableStateOf("Все") }
        var byDate by remember { mutableStateOf(false) }
        if (tab == 2) Settings(all) else {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                listOf("Секретов" to all.size, "Избранное" to all.count { it.favorite }).forEach { (name, count) ->
                    Card(Modifier.weight(1f), shape = RoundedCornerShape(24.dp)) {
                        Column(Modifier.padding(20.dp)) { Text("$count", fontSize = 34.sp, color = FlowOrange); Text(name) }
                    }
                }
            }
            val soon = all.count { it.expires.isNotEmpty() && validDate(it.expires) && LocalDate.parse(it.expires) <= LocalDate.now().plusDays(14) }
            if (soon > 0) Text("Истекают или истекли: $soon", color = MaterialTheme.colorScheme.error)
            Text("Orbit: домашний сервер не подключён", fontSize = 13.sp)
            OutlinedTextField(query, { query = it }, Modifier.fillMaxWidth(), label = { Text("Поиск") }, singleLine = true, shape = RoundedCornerShape(20.dp))
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                item { FilterChip(byDate, { byDate = !byDate }, { Text("По сроку") }) }
                items(listOf("Все") + categories) { FilterChip(category == it, { category = it }, { Text(it) }) }
            }
        }
        if (tab != 2) LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(all.filter { (it.title.contains(query, true) || it.tags.contains(query, true)) && (tab != 1 || it.favorite) && (category == "Все" || it.category == category) }.sortedBy { if (byDate) it.expires.ifEmpty { "9999" } else it.title.lowercase() }, key = { it.id }) { item ->
                Card(Modifier.fillMaxWidth().animateContentSize(), shape = RoundedCornerShape(24.dp)) {
                    Column(Modifier.padding(16.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(item.title, Modifier.weight(1f), fontSize = 18.sp)
                            TextButton({ commit(all.map { if (it.id == item.id) it.copy(favorite = !it.favorite) else it }) }) { Text(if (item.favorite) "★" else "☆", fontSize = 22.sp) }
                        }
                        Text(item.category, fontSize = 12.sp, color = FlowOrange)
                        Text(if (shown == item.id) item.secret else "••••••••")
                        if (item.expires.isNotEmpty()) Text("Действует до ${item.expires}", fontSize = 12.sp)
                        if (shown == item.id) item.extra.filterValues { it.isNotEmpty() }.forEach { (name, value) ->
                            Text("$name: $value")
                            TextButton({ copy(value) }) { Text("Копировать: $name") }
                        }
                        Row {
                            TextButton({ copy(item.secret) }) { Text("Копия") }
                            TextButton({ shown = if (shown == item.id) "" else item.id }) { Text("Показ") }
                            TextButton({ edit = item }) { Text("Изменить") }
                            TextButton({ remove = item }) { Text("Удалить") }
                        }
                    }
                }
            }
        }
        Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(32.dp), color = MaterialTheme.colorScheme.surface.copy(alpha = 0.92f), shadowElevation = 8.dp) {
            Row(Modifier.padding(8.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
                TextButton({ tab = 0 }) { Text("Главная", fontWeight = if (tab == 0) FontWeight.Bold else null) }
                TextButton({ tab = 1 }) { Text("Избранное", fontWeight = if (tab == 1) FontWeight.Bold else null) }
                FloatingActionButton({ edit = Item(UUID.randomUUID().toString(), "", "", "") }, containerColor = FlowOrange) { Text("+", fontSize = 28.sp) }
                TextButton({ tab = 2 }) { Text("Настройки", fontWeight = if (tab == 2) FontWeight.Bold else null) }
            }
        }
        edit?.let { start ->
            var item by remember(start.id) { mutableStateOf(start) }
            AlertDialog(
                onDismissRequest = { edit = null },
                confirmButton = {
                    TextButton({
                        val next = if (all.any { it.id == item.id }) all.map { if (it.id == item.id) item else it } else all + item
                        if (commit(next)) edit = null
                    }, enabled = item.title.isNotBlank() && item.secret.isNotEmpty() && validDate(item.expires)) { Text("Сохранить") }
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
                        item.extra.forEach { (name, value) ->
                            OutlinedTextField(value, { item = item.copy(extra = item.extra + (name to it)) }, label = { Text(name) }, visualTransformation = PasswordVisualTransformation())
                        }
                        var field by remember { mutableStateOf("") }
                        OutlinedTextField(field, { field = it }, label = { Text("Название нового поля") })
                        TextButton({ item = item.copy(extra = item.extra + (field.trim() to "")); field = "" },
                            enabled = field.isNotBlank() && field.trim() !in item.extra) { Text("Добавить поле") }
                        OutlinedTextField(item.expires, { item = item.copy(expires = it.trim()) }, label = { Text("Срок: ГГГГ-ММ-ДД") }, isError = !validDate(item.expires))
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
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Button({ items = null }) { Text("Заблокировать сейчас") }
            Text("Блокировка после ухода в фон")
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(0 to "Сразу", 30 to "30 с", 60 to "1 мин").forEach { (value, name) ->
                    FilterChip(seconds == value, { seconds = value; prefs.edit().putInt("timeout", value).apply() }, { Text(name) })
                }
            }
            Text("Резервная копия")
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
            Text("История действий")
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
