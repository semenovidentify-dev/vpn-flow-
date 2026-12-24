package media.semenov.flow.vault

import android.content.*
import android.os.*
import android.view.WindowManager
import android.view.View
import android.net.Uri
import android.provider.Settings as AndroidSettings
import android.view.autofill.AutofillManager
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardType
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.biometric.BiometricManager.Authenticators.*
import androidx.biometric.BiometricPrompt
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.Image
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.fragment.app.FragmentActivity
import media.semenov.flow.kit.FlowTheme
import java.security.SecureRandom
import java.util.UUID
import java.time.LocalDate
import java.time.LocalDateTime
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.LinearOutSlowInEasing
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.activity.compose.BackHandler
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import kotlinx.coroutines.delay
import java.net.URI
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.lifecycle.LifecycleEventObserver

private val categories = listOf("API-ключи", "Пароли", "Telegram", "SSH", "VPN", "Заметки", "Прочее")

private val templates = mapOf(
    "OpenAI" to ("API-ключи" to listOf("Organization ID")), "Claude" to ("API-ключи" to emptyList()),
    "Gemini" to ("API-ключи" to listOf("Project ID")), "Google API" to ("API-ключи" to emptyList()), "GitHub" to ("API-ключи" to listOf("Логин")),
    "Яндекс" to ("API-ключи" to listOf("OAuth Client ID", "OAuth Client Secret")),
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
    private var showLockedFallback by mutableStateOf(false)
    private var autoPromptOnResume = false
    private var promptInFlight = false
    private var pendingAuthenticationAt = 0L
    private lateinit var biometricPrompt: BiometricPrompt
    private var pendingReview by mutableStateOf<ImportDraft?>(null)
    private var reviewGeneration = 0L
    private var importReviewActive = false

    private fun takeReview(intent: Intent?): ImportDraft? {
        if (intent?.action != PendingImportReview.ACTION) return null
        val nonce = runCatching { intent.getStringExtra(PendingImportReview.TOKEN) }.getOrNull()
        runCatching { intent.removeExtra(PendingImportReview.TOKEN) }
        setIntent(Intent(this, MainActivity::class.java).setAction(Intent.ACTION_MAIN))
        return PendingImportReview.take(nonce, SystemClock.elapsedRealtime())
    }

    private fun retainReview(draft: ImportDraft) {
        pendingReview = draft
        val generation = ++reviewGeneration
        Handler(Looper.getMainLooper()).postDelayed({
            if (reviewGeneration == generation) pendingReview = null
        }, (draft.expiresAt - SystemClock.elapsedRealtime()).coerceAtLeast(0))
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        val draft = takeReview(intent) ?: return
        // Never reuse another in-flight prompt to confirm a newly offered credential.
        if (promptInFlight || unlockLoadInProgress) {
            android.widget.Toast.makeText(this, "Дождитесь разблокировки и отправьте ключ ещё раз.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        pendingAuthenticationAt = 0L
        lock(automatic = true)
        tab = 0
        retainReview(draft)
        if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) unlock()
    }

    override fun onDestroy() {
        // Delayed handlers can retain this old Activity briefly; drop decrypted state now.
        unlockEpoch++
        items = null
        pendingReview = null
        pendingAuthenticationAt = 0L
        importReviewActive = false
        super.onDestroy()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) clearExpiredVaultClipboard(applicationContext)
    }

    override fun onCreate(state: Bundle?) {
        // The cold-start system window uses VaultLaunchTheme (white). Restore the
        // ordinary device theme first; Compose and authentication follow system dark mode.
        setTheme(android.R.style.Theme_DeviceDefault_NoActionBar)
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        // Never expose Vault fields to another configured autofill provider.
        window.decorView.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        enableEdgeToEdge()
        // Register once per Activity so AndroidX can deliver retained biometric callbacks.
        biometricPrompt = BiometricPrompt(this, mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                promptInFlight = false
                if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) finishUnlock()
                else pendingAuthenticationAt = SystemClock.elapsedRealtime()
            }
            override fun onAuthenticationError(code: Int, message: CharSequence) {
                promptInFlight = false
                pendingAuthenticationAt = 0L
                autoPromptOnResume = false
                items = null
                showLockedFallback = true
                pendingReview = null
                importReviewActive = false
                error = if (code == BiometricPrompt.ERROR_USER_CANCELED || code == BiometricPrompt.ERROR_CANCELED || code == BiometricPrompt.ERROR_NEGATIVE_BUTTON) "" else message.toString()
            }
        })
        // A fresh launch prompts automatically. A recreated/cancelled Activity has an explicit retry.
        autoPromptOnResume = state == null
        showLockedFallback = state != null
        if (state == null) takeReview(intent)?.let { retainReview(it) }
        else if (intent?.action == PendingImportReview.ACTION) { takeReview(intent) /* discard any stale review on recreation */ }
        setContent {
            FlowTheme {
                val base = MaterialTheme.colorScheme
                val dark = isSystemInDarkTheme()
                val blue = if (dark) Color(0xFF74B6FF) else Color(0xFF0069DE)
                val onBlue = if (dark) Color(0xFF102A47) else Color.White
                val container = if (dark) Color(0xFF123B60) else Color(0xFFD7E9FF)
                val onContainer = if (dark) Color(0xFFC4E0FF) else Color(0xFF0B3566)
                // Override only this app's action palette; other FlowKit apps and branded glyphs stay unchanged.
                MaterialTheme(
                    colorScheme = base.copy(primary = blue, onPrimary = onBlue,
                        primaryContainer = container, onPrimaryContainer = onContainer,
                        secondary = blue, onSecondary = onBlue,
                        secondaryContainer = container, onSecondaryContainer = onContainer,
                        tertiary = blue, onTertiary = onBlue,
                        tertiaryContainer = container, onTertiaryContainer = onContainer,
                        surfaceTint = blue),
                    typography = MaterialTheme.typography, shapes = MaterialTheme.shapes
                ) {
                    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                        Column(Modifier.safeDrawingPadding().padding(horizontal = 16.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error, fontSize = 13.sp)
                            items?.let { Home(it) } ?: if (showLockedFallback) LockedCard(::unlock) else Unit
                        }
                    }
                }
            }
        }
    }

    private var tab by mutableStateOf(0)
    private var pending: ByteArray? = null
    private var incoming by mutableStateOf<ByteArray?>(null)
    private var backupBusy by mutableStateOf(false)
    private var incomingName by mutableStateOf<String?>(null)
    private data class BackupNotice(val text: String, val failed: Boolean = false)
    private var backupNotice by mutableStateOf<BackupNotice?>(null)
    private fun backupMessage(text: String, failed: Boolean = false) { backupNotice = BackupNotice(text, failed) }
    private fun clearBackupSelection() { incoming = null; incomingName = null }
    private var stoppedAt = 0L
    private val prefs by lazy { getSharedPreferences("settings", MODE_PRIVATE) }

    private val exporter = registerForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val data = pending; pending = null
        if (uri == null) {
            backupBusy = false
            backupMessage("Экспорт отменён.")
            return@registerForActivityResult
        }
        if (data == null) {
            // Activity/process recreation may lose the prepared RAM snapshot while
            // Android still returns a newly created document. Never claim it was saved.
            backupBusy = false
            backupMessage("Копия не записана. Повторите экспорт.", failed = true)
            return@registerForActivityResult
        }
        backupBusy = true
        lifecycleScope.launch {
            try {
                val written = withContext(Dispatchers.IO) {
                    runCatching {
                        contentResolver.openOutputStream(uri, "wt")!!.use { it.write(data) }
                        // SAF providers may be write-only. Distinguish a confirmed read-back,
                        // mismatch, and an unavailable read without claiming all are verified.
                        val readBack = runCatching {
                            contentResolver.openInputStream(uri)!!.use { it.readNBytesCompat(Backup.MAX_FILE_BYTES) }
                        }
                        when {
                            readBack.isFailure -> BackupNotice("Копия записана. Проверка чтением недоступна.")
                            readBack.getOrThrow().contentEquals(data) -> BackupNotice("Копия сохранена и проверена.")
                            else -> BackupNotice("Проверка копии не прошла. Повторите экспорт.", true)
                        }
                    }
                }
                backupNotice = written.getOrElse { BackupNotice("Не удалось записать копию.", true) }
            } finally { backupBusy = false }
        }
    }
    private val importer = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        // A new document result (including cancellation) supersedes the old selection;
        // never leave a previously selected backup behind a failed new read.
        clearBackupSelection()
        if (uri == null) { backupBusy = false; backupMessage("Копия не выбрана."); return@registerForActivityResult }
        backupBusy = true
        backupNotice = null
        // Reading an encrypted file needs no plaintext access and never restores it automatically.
        lifecycleScope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    runCatching {
                        val bytes = contentResolver.openInputStream(uri)!!.use { it.readNBytesCompat(Backup.MAX_FILE_BYTES) }
                        bytes to backupDisplayName(uri)
                    }
                }
                result.onSuccess { (bytes, name) ->
                    if (Backup.isCandidate(bytes)) {
                        incoming = bytes; incomingName = name
                        backupMessage("Копия выбрана. Введите пароль для проверки.")
                    } else { bytes.fill(0); backupMessage("Файл не является поддерживаемой копией FVB1.", true) }
                }.onFailure {
                    clearBackupSelection()
                    backupMessage("Не удалось прочитать файл (предел 5 МБ).", true)
                }
            } finally { backupBusy = false }
        }
    }

    private fun backupDisplayName(uri: Uri): String = runCatching {
        val key = android.provider.OpenableColumns.DISPLAY_NAME
        contentResolver.query(uri, arrayOf(key), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }?.filterNot { it.isISOControl() || Character.getType(it) == Character.FORMAT.toInt() }
            ?.trim()?.take(80)?.ifBlank { "Выбранная копия" }
    }.getOrNull() ?: "Выбранная копия"

    private fun java.io.InputStream.readNBytesCompat(limit: Int): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        while (true) {
            val n = read(buffer)
            if (n < 0) return out.toByteArray()
            if (n == 0) throw java.io.IOException("Document provider returned no data")
            require(out.size() <= limit - n) { "Backup file size limit" }
            out.write(buffer, 0, n)
        }
    }

    private fun timeout() = prefs.getInt("timeout", 0)
    private var unlockLoadInProgress = false
    private var unlockEpoch = 0L

    private fun lock(automatic: Boolean) {
        unlockEpoch++
        pendingReview = null
        importReviewActive = false
        items = null
        autoPromptOnResume = automatic
        showLockedFallback = !automatic
    }

    override fun onStop() {
        super.onStop()
        // An Android credential/biometric Activity may temporarily obscure this Activity.
        // Do not schedule another automatic prompt while that authentication is in flight.
        if (promptInFlight) { stoppedAt = 0L; return }
        if (unlockLoadInProgress) {
            // An authenticated disk operation may finish, but its result must not become
            // visible after the foreground session has been lost.
            lock(automatic = false)
            stoppedAt = 0L
            return
        }
        if (items == null) { pendingReview = null; stoppedAt = 0L; return }
        if (importReviewActive) { lock(automatic = true); return }
        stoppedAt = SystemClock.elapsedRealtime()
        if (timeout() == 0) lock(automatic = true)
        else Handler(Looper.getMainLooper()).postDelayed({
            if (!promptInFlight && stoppedAt != 0L && SystemClock.elapsedRealtime() - stoppedAt >= timeout() * 1000L && items != null)
                lock(automatic = true)
        }, timeout() * 1000L)
    }

    override fun onStart() {
        super.onStart()
        if (!promptInFlight && stoppedAt != 0L && items != null && SystemClock.elapsedRealtime() - stoppedAt >= timeout() * 1000L)
            lock(automatic = true)
        stoppedAt = 0L
    }

    override fun onPostResume() {
        super.onPostResume()
        if (pendingAuthenticationAt != 0L) {
            val age = SystemClock.elapsedRealtime() - pendingAuthenticationAt
            pendingAuthenticationAt = 0L
            if (age <= 10_000L) finishUnlock()
            else { pendingReview = null; showLockedFallback = true }
            return
        }
        if (autoPromptOnResume && items == null && !promptInFlight && !unlockLoadInProgress) {
            autoPromptOnResume = false
            unlock()
        }
    }

    private data class UnlockOutcome(val entries: List<Item>?, val message: String)

    private fun finishUnlock() {
        if (unlockLoadInProgress) return
        stoppedAt = 0L
        pendingAuthenticationAt = 0L
        unlockLoadInProgress = true
        val epoch = ++unlockEpoch
        lifecycleScope.launch {
            val outcome = withContext(Dispatchers.IO) {
                val inbox = EncryptedInbox(this@MainActivity)
                val imported = runCatching { inbox.drainAfterUnlock(vault) }
                if (imported.exceptionOrNull() is InboxAckFailure) {
                    UnlockOutcome(null, "Сохранения записаны, но очередь не подтверждена. Повторите вход.")
                } else if (imported.isSuccess) {
                    if (!inbox.ready()) runCatching { inbox.provisionAfterUnlock() }
                    UnlockOutcome(imported.getOrThrow(), if (inbox.ready()) "" else
                        "Защищённое автосохранение пока недоступно. Повторите вход перед его настройкой.")
                } else {
                    // Preserve queue and load the last valid authenticated vault if possible.
                    val existing = runCatching { vault.load() }.getOrNull()
                    UnlockOutcome(existing, when {
                        existing == null -> "Не удалось открыть хранилище. Файл не изменён."
                        imported.exceptionOrNull() is InboxCollisionFailure -> "Конфликт записи в защищённой очереди. Очередь сохранена, автосохранение приостановлено."
                        else -> "Не удалось обработать защищённые сохранения. Они не удалены."
                    })
                }
            }
            unlockLoadInProgress = false
            if (epoch != unlockEpoch || !lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                items = null
                pendingReview = null
                importReviewActive = false
                showLockedFallback = true
                autoPromptOnResume = false
                return@launch
            }
            items = outcome.entries
            error = outcome.message
            showLockedFallback = outcome.entries == null
            if (outcome.entries == null) { pendingReview = null; importReviewActive = false }
        }
    }

    private fun unlock() {
        if (promptInFlight || unlockLoadInProgress) return
        pendingAuthenticationAt = 0L
        autoPromptOnResume = false
        promptInFlight = true
        showLockedFallback = false
        items = null
        error = ""
        val info = BiometricPrompt.PromptInfo.Builder().setTitle("Вход в Ключи")
            .setAllowedAuthenticators(BIOMETRIC_STRONG or DEVICE_CREDENTIAL).build()
        runCatching { biometricPrompt.authenticate(info) }
            .onFailure {
                promptInFlight = false
                pendingReview = null
                importReviewActive = false
                showLockedFallback = true
                error = "Не удалось запустить разблокировку. Повторите попытку."
            }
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

    @OptIn(ExperimentalComposeUiApi::class)
    @Composable
    private fun ColumnScope.Home(all: List<Item>) {
        var query by remember { mutableStateOf("") }
        val focusManager = LocalFocusManager.current
        val keyboard = LocalSoftwareKeyboardController.current
        fun clearSearch() { query = ""; focusManager.clearFocus(); keyboard?.hide() }
        fun openManagement() { clearSearch(); tab = 2 }
        var edit by remember { mutableStateOf<Item?>(null) }
        var reviewId by remember { mutableStateOf<String?>(null) }
        var reviewExpiry by remember { mutableLongStateOf(0L) }
        var reviewSource by remember { mutableStateOf<String?>(null) }
        var reviewViaPaste by remember { mutableStateOf(false) }
        fun dismissEditor() {
            edit = null; reviewId = null; reviewExpiry = 0L; reviewSource = null; reviewViaPaste = false
            importReviewActive = false
        }
        LaunchedEffect(pendingReview) {
            val draft = pendingReview ?: return@LaunchedEffect
            pendingReview = null
            if (draft.expiresAt <= SystemClock.elapsedRealtime()) return@LaunchedEffect
            val id = UUID.randomUUID().toString()
            val suggestion = draft.suggestion
            val origin = draft.sourcePackage
            val extra = if (draft.login != null) mapOf("Логин" to draft.login) else emptyMap()
            edit = Item(id, suggestion?.service ?: origin.orEmpty(), draft.secret,
                origin?.let { "Приложение: $it" }.orEmpty(),
                category = suggestion?.category ?: if (origin != null) "Пароли" else "Прочее",
                type = suggestion?.service ?: "Своя", extra = extra, sourceApp = draft.sourceIdentity)
            reviewId = id; reviewExpiry = draft.expiresAt; reviewSource = origin; reviewViaPaste = false
            importReviewActive = true
        }
        LaunchedEffect(reviewId, reviewExpiry) {
            val id = reviewId ?: return@LaunchedEffect
            delay((reviewExpiry - SystemClock.elapsedRealtime()).coerceAtLeast(0L))
            if (reviewId == id) { dismissEditor(); error = "Время подтверждения истекло. Добавьте запись заново." }
        }
        var remove by remember { mutableStateOf<Item?>(null) }
        var detailId by remember { mutableStateOf<String?>(null) }
        var category by remember { mutableStateOf("Все") }
        // A different category begins at its own top instead of retaining a stale anchor.
        val categoryListState = key(category) { rememberLazyListState() }
        val selectedItem = detailId?.let { id -> all.firstOrNull { it.id == id } }
        if (selectedItem != null) {
            BackHandler { detailId = null }
            VaultDetailsScreen(
                item = selectedItem,
                onClose = { detailId = null },
                onCopy = ::copy,
                onEdit = { detailId = null; edit = selectedItem },
                onDelete = { remove = selectedItem }
            )
            remove?.let { item ->
                VaultDeleteConfirmation(item,
                    onConfirm = { if (commit(all - item)) { detailId = null; remove = null } },
                    onDismiss = { remove = null })
            }
            return
        }
        BackHandler(enabled = tab != 2 && query.isNotEmpty()) { clearSearch() }
        // Stable ordering depends on records only; a query or chip tap does not sort again.
        val sorted = remember(all) {
            all.sortedWith(compareBy<Item> {
                if (it.expires.isNotEmpty() && validDate(it.expires)) LocalDate.parse(it.expires) else LocalDate.MAX
            }.thenBy { it.title.lowercase() })
        }
        val filtered = remember(sorted, query, category) {
            sorted.filter { (it.title.contains(query, true) || it.tags.contains(query, true)) && (category == "Все" || it.category == category) }
        }
        if (tab == 2) {
            BackHandler { tab = 0 }
            Settings(all)
        } else {
            val today = LocalDate.now()
            val soon = remember(all, today) { all.count { it.expires.isNotEmpty() && validDate(it.expires) && LocalDate.parse(it.expires) <= today.plusDays(14) } }
            if (soon > 0) Text("Истекают или истекли: $soon", color = MaterialTheme.colorScheme.error, fontSize = 13.sp)
            VaultSearch(query) { query = it }
            BoxWithConstraints(Modifier.fillMaxWidth()) {
                val names = listOf("Все", "API-ключи", "Пароли")
                val density = LocalDensity.current
                val measurer = rememberTextMeasurer()
                val textStyle = LocalTextStyle.current.copy(fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.Medium)
                val glyphWidth = (24 * vaultGlyphScale()).dp
                val groupWidths = names.map { label ->
                    val textWidth = with(density) {
                        measurer.measure(AnnotatedString(label), style = textStyle, softWrap = false, maxLines = 1).size.width.toDp()
                    }
                    glyphWidth + 4.dp + textWidth
                }
                val groupTotal = groupWidths.fold(0.dp) { total, width -> total + width }
                // Fit measured content, not an arbitrary screen width/font breakpoint.
                val gap = if (maxWidth >= groupTotal + 64.dp) 8.dp else 6.dp
                val minPadding = if (maxWidth >= groupTotal + gap * 2 + 48.dp) 8.dp else 3.dp
                val available = maxWidth - gap * 2
                if (available >= groupTotal + minPadding * 6) {
                    val extra = (available - groupTotal) / 3f
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(gap)) {
                        names.forEachIndexed { index, name ->
                            VaultChip(name, category == name, Modifier.weight((groupWidths[index] + extra).value), horizontalPadding = minPadding) { category = name }
                        }
                    }
                } else LazyRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(names) { name -> VaultChip(name, category == name, horizontalPadding = 6.dp) { category = name } }
                }
            }
        }
        if (tab != 2 && filtered.isEmpty()) {
            // Empty content is centered within the actual area between filters and controls.
            Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 16.dp),
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    VaultKeyringMark(size = 76, description = null)
                    val emptyLabel = when {
                        query.isNotBlank() -> "Ничего не найдено"
                        category == "Пароли" -> "Пока нет паролей"
                        category == "API-ключи" -> "Пока нет API-ключей"
                        else -> "Пока нет записей"
                    }
                    Text(emptyLabel,
                        fontSize = 14.sp, lineHeight = 18.sp, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        if (tab != 2 && filtered.isNotEmpty()) LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = categoryListState, verticalArrangement = Arrangement.spacedBy(0.dp)) {
            itemsIndexed(filtered, key = { _, item -> item.id }) { index, item ->
                val first = index == 0
                val last = index == filtered.lastIndex
                Surface(
                    onClick = { focusManager.clearFocus(); keyboard?.hide(); detailId = item.id },
                    modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Открыть запись: ${item.title}, ${item.category}" },
                    shape = RoundedCornerShape(
                        topStart = if (first) 22.dp else 0.dp, topEnd = if (first) 22.dp else 0.dp,
                        bottomStart = if (last) 22.dp else 0.dp, bottomEnd = if (last) 22.dp else 0.dp
                    ),
                    color = MaterialTheme.colorScheme.surface
                ) {
                    Column {
                        Row(Modifier.fillMaxWidth().heightIn(min = 64.dp).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            VaultServiceGlyph(item, size = 40)
                            val secondary = if (item.expires.isNotEmpty()) "${item.category} · до ${item.expires}" else item.category
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(item.title, fontSize = 16.sp, lineHeight = 20.sp, fontWeight = FontWeight.Medium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                Text(secondary, fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                }
            }
        }
        if (tab != 2) {
            Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp, Alignment.End)) {
                IconButton(onClick = ::openManagement,
                    modifier = Modifier.size(48.dp).semantics { contentDescription = "Управление хранилищем" }) {
                    VaultIcon("dots", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 22)
                }
                VaultGlassAction("plus", "Добавить запись", accent = true) { edit = Item(UUID.randomUUID().toString(), "", "", "") }
            }
        }
        edit?.let { start ->
            var item by remember(start.id) { mutableStateOf(start) }
            var pasteError by remember(start.id) { mutableStateOf(false) }
            var field by remember(start.id) { mutableStateOf("") }
            var showAdvanced by remember(start.id) { mutableStateOf(!validDate(start.expires) || !validWebsite(start.website)) }
            val nameFocus = remember(start.id) { FocusRequester() }
            val newRecord = all.none { it.id == start.id }
            var autoTitle by remember(start.id) {
                mutableStateOf(newRecord && start.title.isNotBlank() && start.title == start.type && templates[start.type]?.first == start.category)
            }
            fun updateTemplateTitle(name: String?) : String {
                val decision = templateTitle(item.title, autoTitle, newRecord, name)
                autoTitle = decision.automatic
                return decision.title
            }
            val suggestion = remember(newRecord, reviewSource, item.secret) { if (newRecord && reviewSource == null) QuickImport.suggest(item.secret) else null }
            val canSave = item.title.isNotBlank() && item.secret.isNotEmpty() && validDate(item.expires) && validWebsite(item.website)
            val editorAccent = MaterialTheme.colorScheme.primary
            fun saveEntry() {
                if (!canSave) return
                val before = all.firstOrNull { it.id == item.id }
                // Native source provenance is metadata only; it never grants an autofill permission.
                val source = item.sourceApp?.takeIf { before != null ||
                    it.matches(installedIdentity(this@MainActivity, it.packageName)) }
                val updated = item.copy(website = item.website.trim(), sourceApp = source).withSaveMetadata(before)
                if (reviewId == item.id && reviewExpiry <= SystemClock.elapsedRealtime()) {
                    dismissEditor(); error = "Время подтверждения истекло. Добавьте запись заново."
                    return
                }
                if (updated == before) dismissEditor()
                else {
                    val next = if (before == null) all + updated else all.map { if (it.id == updated.id) updated else it }
                    if (commit(next)) dismissEditor()
                }
            }
            androidx.compose.ui.window.Dialog(
                onDismissRequest = { dismissEditor() },
                properties = androidx.compose.ui.window.DialogProperties(
                    dismissOnBackPress = true, dismissOnClickOutside = false,
                    securePolicy = androidx.compose.ui.window.SecureFlagPolicy.SecureOn,
                    usePlatformDefaultWidth = false, decorFitsSystemWindows = false
                )
            ) {
                val dialogView = androidx.compose.ui.platform.LocalView.current
                val editorKeyboard = LocalSoftwareKeyboardController.current
                LaunchedEffect(start.id, reviewId) {
                    if (newRecord && reviewId == start.id && item.title.isBlank() && suggestion == null) {
                        delay(150)
                        runCatching {
                            nameFocus.requestFocus()
                            editorKeyboard?.show()
                        }
                    }
                }
                SideEffect {
                    dialogView.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
                    val dialogWindow = (dialogView.parent as? androidx.compose.ui.window.DialogWindowProvider)?.window
                    dialogWindow?.apply {
                        addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        decorView.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
                        setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
                    }
                }
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    Column(Modifier.fillMaxSize().safeDrawingPadding().imePadding()) {
                        Row(
                            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            IconButton(onClick = { dismissEditor() },
                                modifier = Modifier.size(56.dp).semantics { contentDescription = "Назад" }) {
                                VaultIcon("back", size = 22)
                            }
                            Text(if (newRecord) "Новая запись" else "Изменить запись",
                                modifier = Modifier.weight(1f), fontSize = 18.sp, lineHeight = 22.sp,
                                fontWeight = FontWeight.SemiBold)
                            TextButton(onClick = { saveEntry() }, enabled = canSave, modifier = Modifier.heightIn(min = 48.dp),
                                colors = ButtonDefaults.textButtonColors(contentColor = editorAccent), contentPadding = PaddingValues(horizontal = 8.dp)) {
                                Text("Сохранить", fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                        Column(
                            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                                .padding(start = 24.dp, end = 24.dp, top = 8.dp, bottom = 24.dp),
                            verticalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            // Category and service/template are immediately accessible.
                            // Existing values stay editable; unknown input is never guessed.
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Категория", fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    items(categories) { name ->
                                        VaultChip(name, item.category == name) {
                                            val nextType = item.type.takeIf { templates[it]?.first == name } ?: "Своя"
                                            item = item.copy(category = name, type = nextType,
                                                title = if (nextType != item.type) updateTemplateTitle(null) else item.title)
                                        }
                                    }
                                }
                            }
                            val availableTemplates = (listOf("Своя") + templates.keys.filter { it != "Своя" && templates[it]?.first == item.category } + item.type).distinct()
                            // Don't show a meaningless "Своя" selector if there is no other choice.
                            if (availableTemplates.size > 1) Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Шаблон", fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    items(availableTemplates) { name ->
                                        VaultTextPill(if (name == "Своя") "Без шаблона" else name, item.type == name) {
                                            if (name == "Своя") item = item.copy(type = name, title = updateTemplateTitle(null))
                                            else templates[name]?.let { (cat, names) ->
                                                item = item.copy(type = name, category = cat,
                                                    title = updateTemplateTitle(name),
                                                    extra = names.associateWith { item.extra[it] ?: "" } + item.extra)
                                            }
                                        }
                                    }
                                }
                            }
                            VaultEditorField("Название", item.title, { autoTitle = false; item = item.copy(title = it) }, focusRequester = nameFocus)
                            VaultEditorField("Секрет", item.secret,
                                { item = item.copy(secret = it, sourceApp = item.sourceApp?.takeIf { _ -> it == item.secret }); pasteError = false },
                                secret = true)
                            if (item.category == "Пароли") {
                                val loginName = item.extra.keys.firstOrNull {
                                    it.trim().equals("Логин", true) || it.trim().equals("Username", true)
                                } ?: "Логин"
                                VaultEditorField("Логин (необязательно)", item.extra[loginName].orEmpty(),
                                    { item = item.copy(extra = item.extra + (loginName to it)) }, singleLine = true)
                            }
                            if (reviewId != start.id || item.secret.isBlank()) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    TextButton({
                                        // Explicit gesture only. Never poll or coerce URI to text.
                                        val text = readPlainClipboard(normalizeKnownKey = item.category != "Пароли")
                                        pasteError = text == null
                                        if (text != null) {
                                            val guess = QuickImport.suggest(text)?.takeIf {
                                                newRecord && item.title.isBlank() && item.type == "Своя" &&
                                                    (item.category == "Прочее" || item.category == it.category)
                                            }
                                            item = item.copy(secret = text, sourceApp = item.sourceApp?.takeIf { text == item.secret },
                                                title = if (guess != null) updateTemplateTitle(guess.service) else item.title, category = guess?.category ?: item.category,
                                                type = guess?.service ?: item.type)
                                            if (reviewId != start.id || reviewViaPaste) {
                                                reviewId = start.id
                                                reviewExpiry = SystemClock.elapsedRealtime() + QuickImport.TTL_MS
                                                reviewSource = null
                                                reviewViaPaste = true
                                            }
                                            importReviewActive = true
                                        }
                                    }, modifier = Modifier.heightIn(min = 48.dp), colors = ButtonDefaults.textButtonColors(contentColor = editorAccent),
                                        contentPadding = PaddingValues(horizontal = 4.dp)) {
                                        Text("Вставить ключ", textAlign = TextAlign.Center)
                                    }
                                    if (item.category == "Пароли") TextButton(
                                        { item = item.copy(secret = password(), sourceApp = null); pasteError = false },
                                        modifier = Modifier.heightIn(min = 48.dp).weight(1f),
                                        colors = ButtonDefaults.textButtonColors(contentColor = editorAccent),
                                        contentPadding = PaddingValues(horizontal = 4.dp)) {
                                        Text("Сгенерировать", textAlign = TextAlign.Center)
                                    }
                                }
                            }
                            if (pasteError) Text("Нет подходящего текста в буфере.", fontSize = 14.sp, color = MaterialTheme.colorScheme.error)
                            suggestion?.takeIf { it.category != item.category || it.service != item.type }?.let { guess ->
                                AssistChip(onClick = {
                                    item = item.copy(title = updateTemplateTitle(guess.service), category = guess.category, type = guess.service)
                                }, label = { Text("Похоже на ключ ${guess.service}") })
                            }
                            // Rare metadata and all pre-existing custom fields remain intact but
                            // are deliberately collapsed for ordinary API-key workflows.
                            TextButton({ showAdvanced = !showAdvanced }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                                contentPadding = PaddingValues(0.dp),
                                colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.onSurfaceVariant)) {
                                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text("Дополнительно", fontSize = 14.sp)
                                    VaultIcon(if (showAdvanced) "chevron-up" else "chevron-down",
                                        tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 16)
                                }
                            }
                            if (showAdvanced) {
                                if (reviewId == start.id) Text(if (reviewViaPaste) "Вставка из буфера обмена" else reviewSource?.let { "От приложения: $it" } ?: "Импорт выбранного текста",
                                    fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                VaultEditorField("Теги", item.tags, { item = item.copy(tags = it) })
                                VaultEditorField("Сайт (необязательно)", item.website, { item = item.copy(website = it) },
                                    placeholder = "https://example.com", singleLine = true, isError = !validWebsite(item.website),
                                    keyboardType = KeyboardType.Uri)
                                item.extra.forEach { (name, value) ->
                                    if (item.category != "Пароли" || !(name.trim().equals("Логин", true) || name.trim().equals("Username", true))) {
                                        VaultEditorField(name, value, { item = item.copy(extra = item.extra + (name to it)) }, secret = true)
                                    }
                                }
                                VaultEditorField("Название нового поля", field, { field = it }, singleLine = true)
                                TextButton({ item = item.copy(extra = item.extra + (field.trim() to "")); field = "" },
                                    enabled = field.isNotBlank() && field.trim() !in item.extra,
                                    modifier = Modifier.heightIn(min = 48.dp), colors = ButtonDefaults.textButtonColors(contentColor = editorAccent)) {
                                    Text("Добавить поле")
                                }
                                VaultEditorField("Срок", item.expires, { item = item.copy(expires = it.trim()) },
                                    placeholder = "ГГГГ-ММ-ДД", singleLine = true, isError = !validDate(item.expires))
                                if (item.category != "Пароли") TextButton(
                                    { item = item.copy(secret = password(), sourceApp = null); pasteError = false },
                                    modifier = Modifier.heightIn(min = 48.dp), colors = ButtonDefaults.textButtonColors(contentColor = editorAccent)) {
                                    Text("Сгенерировать")
                                }
                            }
                        }
                    }
                }
            }
        }

    }

    @Composable
    private fun ColumnScope.Settings(all: List<Item>) {
        var pass by remember { mutableStateOf("") }
        var seconds by remember { mutableStateOf(timeout()) }
        var showHistory by remember { mutableStateOf(false) }
        val manager = getSystemService(AutofillManager::class.java)
        val supported = manager?.isAutofillSupported == true
        fun providerSelected(): Boolean? = if (!supported) null else
            runCatching { manager?.hasEnabledAutofillServices() }.getOrNull()
        var selectedProvider by remember { mutableStateOf(providerSelected()) }
        DisposableEffect(manager) {
            val observer = LifecycleEventObserver { _, event ->
                if (event == Lifecycle.Event.ON_RESUME) selectedProvider = providerSelected()
            }
            lifecycle.addObserver(observer)
            onDispose { lifecycle.removeObserver(observer) }
        }
        Column(Modifier.weight(1f).fillMaxWidth()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                IconButton(onClick = { tab = 0 }, modifier = Modifier.size(56.dp).semantics { contentDescription = "Назад" }) {
                    VaultIcon("back", size = 22)
                }
                Text("Настройки", modifier = Modifier.weight(1f), textAlign = TextAlign.Center,
                    fontSize = 18.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.width(56.dp))
            }
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 24.dp),
                verticalArrangement = Arrangement.spacedBy(24.dp)) {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Безопасность", fontSize = 17.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold)
                    OutlinedButton({ lock(automatic = false) }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                        shape = RoundedCornerShape(20.dp)) {
                        VaultIcon("lock", size = 18, tint = MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.width(8.dp)); Text("Заблокировать сейчас", fontSize = 15.sp)
                    }
                    Text("Блокировка после ухода в фон", fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(listOf(0 to "Сразу", 30 to "30 с", 60 to "1 мин")) { (value, name) ->
                            VaultTextPill(name, seconds == value) {
                                seconds = value; prefs.edit().putInt("timeout", value).apply()
                            }
                        }
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Резервная копия", fontSize = 17.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold)
                    VaultEditorField("Пароль копии (от 10 символов)", pass, { pass = it }, secret = true, singleLine = true)
                    Button({
                        if (!backupBusy && items != null) {
                            val epoch = unlockEpoch
                            val passwordChars = pass.toCharArray()
                            val snapshot = all
                            backupBusy = true
                            backupNotice = null
                            lifecycleScope.launch {
                                var pickerStarted = false
                                try {
                                    val result = withContext(Dispatchers.IO) {
                                        runCatching {
                                            val plain = vault.encode(snapshot)
                                            try { Backup.seal(passwordChars, plain) } finally { plain.fill(0) }
                                        }
                                    }
                                    // Hand off only while the original authenticated epoch remains
                                    // valid and Settings is foreground (configured grace still applies).
                                    if (epoch == unlockEpoch && items != null && tab == 2 &&
                                        lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                                        result.onSuccess { encrypted ->
                                            pending = encrypted
                                            pass = ""
                                            try { exporter.launch("flow-vault.fvb"); pickerStarted = true }
                                            catch (_: Exception) { pending = null; backupMessage("Не удалось открыть выбор файла.", true) }
                                        }.onFailure {
                                            backupMessage(if (it is BackupTooLarge) "Копия превышает 5 МБ. Экспорт отменён." else "Не удалось подготовить копию.", true)
                                        }
                                    } else backupMessage("Экспорт отменён после смены сеанса. Повторите.", true)
                                } finally {
                                    passwordChars.fill('\u0000')
                                    if (!pickerStarted) backupBusy = false
                                }
                            }
                        }
                    }, enabled = pass.length >= 10 && !backupBusy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                        shape = RoundedCornerShape(20.dp), elevation = null) { Text("Экспортировать", fontSize = 15.sp) }
                    OutlinedButton({
                        if (!backupBusy) {
                            clearBackupSelection()
                            pass = ""
                            backupNotice = null
                            backupBusy = true
                            try { importer.launch(arrayOf("*/*")) }
                            catch (_: Exception) { backupBusy = false; backupMessage("Не удалось открыть выбор файла.", true) }
                        }
                    }, enabled = !backupBusy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                        shape = RoundedCornerShape(20.dp)) { Text("Выбрать копию", fontSize = 15.sp) }
                    incoming?.let { data ->
                        Text("Выбрано: ${incomingName ?: "Выбранная копия"}", fontSize = 14.sp, lineHeight = 18.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Button({
                            if (!backupBusy && items != null) {
                                val epoch = unlockEpoch
                                val passwordChars = pass.toCharArray()
                                backupBusy = true
                                backupNotice = null
                                lifecycleScope.launch {
                                    try {
                                        val result = withContext(Dispatchers.IO) {
                                            runCatching {
                                                val plain = Backup.open(passwordChars, data)
                                                try { vault.decode(plain) } finally { plain.fill(0) }
                                            }
                                        }
                                        val current = items
                                        // Restore must never commit after losing authentication or foreground.
                                        if (epoch == unlockEpoch && current != null && tab == 2 &&
                                            lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                                            result.onSuccess { restored ->
                                                runCatching { BackupMerge.plan(current, restored) }
                                                    .onSuccess { plan ->
                                                        // No empty commit/log entry and no overwrite of local IDs.
                                                        if (plan.additions.isEmpty() || commit(current + plan.additions)) {
                                                            clearBackupSelection(); pass = ""
                                                            val summary = buildString {
                                                                append("Добавлено записей: ${plan.additions.size}")
                                                                if (plan.identical > 0) append(". Совпадений пропущено: ${plan.identical}")
                                                                if (plan.conflicts > 0) append(". Конфликтов пропущено: ${plan.conflicts} (местные записи не изменены)")
                                                            }
                                                            backupMessage(summary)
                                                        } else backupMessage("Не удалось восстановить копию.", true)
                                                    }.onFailure {
                                                        backupMessage(if (it is BackupMerge.ConflictingIds)
                                                            "В копии есть разные записи с одинаковым ID. Восстановление отменено."
                                                        else "Некорректные записи в копии. Восстановление отменено.", true)
                                                    }
                                            }.onFailure { backupMessage("Неверный пароль или повреждённая копия.", true) }
                                        } else backupMessage("Восстановление отменено после смены сеанса. Повторите.", true)
                                    } finally { passwordChars.fill('\u0000'); backupBusy = false }
                                }
                            }
                        }, enabled = pass.isNotEmpty() && !backupBusy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                            shape = RoundedCornerShape(20.dp), elevation = null) { Text("Восстановить из выбранной", fontSize = 15.sp) }
                    }
                    if (backupBusy) Text("Подождите…", modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                        fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    else backupNotice?.let { notice ->
                        Text(notice.text, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                            fontSize = 14.sp, lineHeight = 19.sp,
                            color = if (notice.failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    // Surface owns both its rounded clip and the click indication;
                    // no nested clickable or overflowing pill ripple on this full-width row.
                    Surface(onClick = { showHistory = !showHistory },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                        shape = RoundedCornerShape(14.dp), color = MaterialTheme.colorScheme.background) {
                        Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("История действий", fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
                            VaultIcon(if (showHistory) "chevron-up" else "chevron-down", size = 16)
                        }
                    }
                    if (showHistory) Text(prefs.getString("history", "").orEmpty().ifEmpty { "Пока пусто" },
                        fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Системное сохранение паролей", fontSize = 17.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold)
                    if (supported) {
                        Text(when (selectedProvider) {
                            true -> "Выбрано в Android"
                            false -> "Не выбрано в Android"
                            null -> "Статус Android недоступен"
                        }, fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("После подтверждения Android пароль попадёт в защищённую очередь и появится при следующем входе. Автоподстановки и веб-форм нет.",
                            fontSize = 14.sp, lineHeight = 19.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("Выбор приложения «Ключи» может отключить автозаполнение Google. Вернуть прежний сервис можно в настройках Android.",
                            fontSize = 14.sp, lineHeight = 19.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        OutlinedButton({
                            runCatching {
                                check(EncryptedInbox(this@MainActivity).ready()) { "Inbox is not ready after authentication" }
                                startActivity(Intent(AndroidSettings.ACTION_REQUEST_SET_AUTOFILL_SERVICE, Uri.parse("package:$packageName")))
                            }.onFailure { error = "Автосохранение недоступно. Повторите разблокировку, затем откройте настройки Android." }
                        }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp), shape = RoundedCornerShape(20.dp),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface)) {
                            Text("Настроить в Android", fontSize = 15.sp)
                        }
                    } else Text("Недоступно на этом устройстве", fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                // No inactive sync placeholder in settings; future sync interfaces are unchanged.
            }
        }
    }

    private fun readPlainClipboard(normalizeKnownKey: Boolean = true): String? = runCatching {
        val board = getSystemService(ClipboardManager::class.java)
        val clip = board.primaryClip ?: return@runCatching null
        if (clip.itemCount != 1 || !clip.description.hasMimeType(ClipDescription.MIMETYPE_TEXT_PLAIN)) return@runCatching null
        val item = clip.getItemAt(0)
        if (item.uri != null || item.intent != null) return@runCatching null
        if (normalizeKnownKey) QuickImport.selectedText(item.text) else QuickImport.plainText(item.text)
    }.getOrNull()

    private fun password(): String {
        val chars = ('a'..'z') + ('A'..'Z') + ('0'..'9') + "!@#%^&*-_".toList()
        val random = SecureRandom()
        return String(CharArray(24) { chars[random.nextInt(chars.size)] })
    }

    private fun copy(secret: String): Boolean {
        val board = getSystemService(ClipboardManager::class.java)
        val label = UUID.randomUUID().toString()
        val clip = ClipData.newPlainText(label, secret)
        // Documented compatibility key; only a rendering hint on supporting OS versions.
        clip.description.extras = PersistableBundle().apply { putBoolean("android.content.extra.IS_SENSITIVE", true) }
        if (runCatching { board.setPrimaryClip(clip) }.isFailure) {
            error = "Не удалось скопировать"
            return false
        }
        vaultClipboardLease.remember(label, SystemClock.elapsedRealtime() + 30_000L)
        window.decorView.performHapticFeedback(android.view.HapticFeedbackConstants.CONFIRM)
        val app = applicationContext
        // One best-effort timeout, then a retry only when the window regains focus.
        // The lease stores no credential text and never polls the clipboard.
        Handler(Looper.getMainLooper()).postDelayed({ clearExpiredVaultClipboard(app) }, 30_000L)
        return true
    }
}

@Composable
private fun ColumnScope.LockedCard(unlock: () -> Unit) {
    val lockAccent = Color(0xFF007AFF)
    Column(
        Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        VaultKeyringMark()
        Spacer(Modifier.height(24.dp))
        Button(
            onClick = unlock,
            modifier = Modifier.widthIn(max = 288.dp).fillMaxWidth().heightIn(min = 54.dp),
            shape = RoundedCornerShape(22.dp),
            colors = ButtonDefaults.buttonColors(containerColor = lockAccent, contentColor = Color.White),
            elevation = null
        ) {
            Text("Разблокировать", fontSize = 18.sp, lineHeight = 22.sp,
                fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
        }
    }
}

@Composable
private fun VaultKeyringMark(size: Int = 132, description: String? = "Связка ключей") {
    val background = MaterialTheme.colorScheme.background
    val graphite = if (isSystemInDarkTheme()) Color(0xFFB1B5BC) else Color(0xFF85888D)
    val vector = remember(background, graphite) {
        // Original circular geometry. The gray ring continues a fraction of a degree
        // under its white continuation to remove a subpixel anti-alias seam.
        ImageVector.Builder(name = "Vault keyring original", defaultWidth = 24.dp, defaultHeight = 24.dp,
            viewportWidth = 24f, viewportHeight = 24f).apply {
            path(stroke = SolidColor(graphite), strokeLineWidth = 1.15f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round) {
                moveTo(16.45f, 5.8f)
                curveTo(16.45f, 8.3681f, 14.3681f, 10.45f, 11.8f, 10.45f)
                curveTo(9.2319f, 10.45f, 7.15f, 8.3681f, 7.15f, 5.8f)
                curveTo(7.15f, 3.2319f, 9.2319f, 1.15f, 11.8f, 1.15f)
                curveTo(14.3681f, 1.15f, 16.45f, 3.2319f, 16.45f, 5.8f)
                close()
            }
            path(fill = SolidColor(graphite)) {
                moveTo(8.1f, 12.45f)
                lineTo(4.12f, 20.88f)
                curveTo(3.97f, 21.17f, 4.02f, 21.46f, 4.25f, 21.66f)
                lineTo(5.15f, 22.43f)
                curveTo(5.37f, 22.62f, 5.64f, 22.66f, 5.93f, 22.51f)
                lineTo(8.0f, 21.46f)
                curveTo(8.27f, 21.33f, 8.34f, 21.1f, 8.2f, 20.82f)
                lineTo(7.55f, 19.5f)
                curveTo(7.42f, 19.23f, 7.49f, 19.02f, 7.75f, 18.89f)
                lineTo(9.38f, 18.03f)
                curveTo(9.63f, 17.9f, 9.7f, 17.66f, 9.58f, 17.39f)
                lineTo(8.91f, 15.92f)
                curveTo(8.82f, 15.72f, 8.95f, 15.52f, 9.16f, 15.42f)
                lineTo(12.02f, 13.21f)
                close()
            }
            path(fill = SolidColor(graphite)) {
                moveTo(14.5f, 10.75f)
                curveTo(14.5f, 13.2077f, 12.5077f, 15.2f, 10.05f, 15.2f)
                curveTo(7.5923f, 15.2f, 5.6f, 13.2077f, 5.6f, 10.75f)
                curveTo(5.6f, 8.2923f, 7.5923f, 6.3f, 10.05f, 6.3f)
                curveTo(12.5077f, 6.3f, 14.5f, 8.2923f, 14.5f, 10.75f)
                close()
            }
            path(fill = SolidColor(background)) {
                moveTo(19.19f, 11.22f)
                curveTo(19.19f, 14.3515f, 16.6515f, 16.89f, 13.52f, 16.89f)
                curveTo(10.3885f, 16.89f, 7.85f, 14.3515f, 7.85f, 11.22f)
                curveTo(7.85f, 8.0885f, 10.3885f, 5.55f, 13.52f, 5.55f)
                curveTo(16.6515f, 5.55f, 19.19f, 8.0885f, 19.19f, 11.22f)
                close()
            }
            path(fill = SolidColor(graphite)) {
                moveTo(11.8f, 13.4f)
                lineTo(15.7f, 21.8f)
                curveTo(15.81f, 22.07f, 16.02f, 22.26f, 16.32f, 22.34f)
                lineTo(18.0f, 22.81f)
                curveTo(18.3f, 22.9f, 18.53f, 22.77f, 18.66f, 22.49f)
                lineTo(19.66f, 20.33f)
                curveTo(19.79f, 20.05f, 19.69f, 19.78f, 19.43f, 19.65f)
                lineTo(18.1f, 18.98f)
                curveTo(17.83f, 18.85f, 17.75f, 18.6f, 17.88f, 18.32f)
                lineTo(18.45f, 17.12f)
                curveTo(18.57f, 16.85f, 18.48f, 16.6f, 18.19f, 16.46f)
                lineTo(16.3f, 15.49f)
                lineTo(15.3f, 13.05f)
                close()
            }
            path(fill = SolidColor(graphite)) {
                moveTo(18.04f, 11.22f)
                curveTo(18.04f, 13.7163f, 16.0163f, 15.74f, 13.52f, 15.74f)
                curveTo(11.0237f, 15.74f, 9.0f, 13.7163f, 9.0f, 11.22f)
                curveTo(9.0f, 8.7237f, 11.0237f, 6.7f, 13.52f, 6.7f)
                curveTo(16.0163f, 6.7f, 18.04f, 8.7237f, 18.04f, 11.22f)
                close()
            }
            path(stroke = SolidColor(graphite), strokeLineWidth = 1.15f, strokeLineCap = StrokeCap.Butt, strokeLineJoin = StrokeJoin.Round) {
                moveTo(16.3484f, 4.8332f)
                curveTo(16.543f, 5.7487f, 16.4568f, 6.7016f, 16.1011f, 7.5673f)
            }
            path(stroke = SolidColor(background), strokeLineWidth = 1.15f, strokeLineCap = StrokeCap.Butt, strokeLineJoin = StrokeJoin.Round) {
                moveTo(16.1193f, 7.5222f)
                curveTo(15.6285f, 8.7532f, 14.6357f, 9.7163f, 13.3904f, 10.1696f)
            }
            path(fill = SolidColor(background)) {
                moveTo(14.5104f, 10.1696f)
                curveTo(14.5104f, 10.7882f, 14.009f, 11.2896f, 13.3904f, 11.2896f)
                curveTo(12.7718f, 11.2896f, 12.2704f, 10.7882f, 12.2704f, 10.1696f)
                curveTo(12.2704f, 9.551f, 12.7718f, 9.0496f, 13.3904f, 9.0496f)
                curveTo(14.009f, 9.0496f, 14.5104f, 9.551f, 14.5104f, 10.1696f)
                close()
            }
        }.build()
    }
    Icon(vector, contentDescription = description,
        modifier = Modifier.size((size * vaultGlyphScale()).dp), tint = Color.Unspecified)
}

@Composable
private fun VaultGlassAction(icon: String, label: String, accent: Boolean, onClick: () -> Unit) {
    val dark = isSystemInDarkTheme()
    val tones = when {
        accent && dark -> listOf(Color(0xFF1987FF), Color(0xFF007AFF))
        accent -> listOf(Color(0xFF1686FF), Color(0xFF007AFF))
        dark -> listOf(Color(0xFF353535).copy(alpha = .94f), Color(0xFF252525).copy(alpha = .90f))
        else -> listOf(Color.White.copy(alpha = .96f), Color(0xFFEAEAEA).copy(alpha = .85f))
    }
    val tint = when {
        accent -> Color.White
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    Surface(onClick = onClick, modifier = Modifier.size(if (accent) 64.dp else 48.dp).semantics { contentDescription = label },
        shape = CircleShape, color = Color.Transparent, shadowElevation = 0.dp,
        border = BorderStroke(0.75.dp, if (accent) Color(0xFF007AFF).copy(alpha = .30f) else MaterialTheme.colorScheme.outlineVariant)) {
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(tones), CircleShape), contentAlignment = Alignment.Center) {
            VaultIcon(icon, tint = tint, size = if (accent) 30 else 22)
        }
    }
}

@Composable
private fun VaultEditorField(
    label: String, value: String, onChange: (String) -> Unit, secret: Boolean = false,
    placeholder: String = "", singleLine: Boolean = false, isError: Boolean = false,
    keyboardType: KeyboardType = if (secret) KeyboardType.Password else KeyboardType.Text,
    focusRequester: FocusRequester? = null
) {
    var focused by remember { mutableStateOf(false) }
    val accent = MaterialTheme.colorScheme.primary
    val outline = when {
        isError -> MaterialTheme.colorScheme.error
        focused -> accent.copy(alpha = .55f)
        else -> Color.Transparent
    }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        // Permanent label: no floating-label measurement or animation on focus.
        Text(label, fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(14.dp),
            color = vaultNeutralSurface(), border = BorderStroke(0.75.dp, outline)) {
            BasicTextField(
                value = value, onValueChange = onChange, singleLine = singleLine, maxLines = if (singleLine) 1 else 4,
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                    .then(if (focusRequester != null) Modifier.focusRequester(focusRequester) else Modifier)
                    .onFocusChanged { focused = it.isFocused }
                    .semantics { contentDescription = label },
                textStyle = TextStyle(color = MaterialTheme.colorScheme.onSurface, fontSize = 16.sp, lineHeight = 22.sp),
                cursorBrush = SolidColor(accent),
                visualTransformation = if (secret) PasswordVisualTransformation() else VisualTransformation.None,
                keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
                decorationBox = { inner ->
                    Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(horizontal = 14.dp, vertical = 12.dp),
                        contentAlignment = Alignment.CenterStart) {
                        if (value.isEmpty() && placeholder.isNotEmpty())
                            Text(placeholder, fontSize = 16.sp, lineHeight = 22.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        inner()
                    }
                }
            )
        }
    }
}

@Composable
private fun VaultSearch(query: String, modifier: Modifier = Modifier, onChange: (String) -> Unit) {
    BasicTextField(
        value = query, onValueChange = onChange, singleLine = true,
        modifier = modifier.fillMaxWidth().semantics { contentDescription = "Поиск" },
        textStyle = TextStyle(color = MaterialTheme.colorScheme.onSurface, fontSize = 16.sp, lineHeight = 20.sp),
        cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
        decorationBox = { inner ->
            Surface(color = vaultNeutralSurface(), shape = RoundedCornerShape(26.dp)) {
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(start = 16.dp, end = 4.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    VaultIcon("search", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 19)
                    Box(Modifier.weight(1f)) {
                        if (query.isEmpty()) Text("Поиск", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 16.sp, lineHeight = 20.sp)
                        inner()
                    }
                    // Keep a stable trailing slot even when empty. Its visual center mirrors
                    // the leading icon while the actual tap target stays 48dp.
                    Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
                        if (query.isNotEmpty()) IconButton(
                            onClick = { onChange("") },
                            modifier = Modifier.size(48.dp).semantics { contentDescription = "Очистить поиск" }
                        ) { VaultIcon("close", tint = MaterialTheme.colorScheme.onSurfaceVariant, size = 18) }
                    }
                }
            }
        })
}

@Composable
private fun vaultGlyphScale(): Float = LocalDensity.current.fontScale.coerceIn(0.9f, 1.6f)

// Search, editor fields, service tiles and selected option capsules share this palette token.
@Composable
private fun vaultNeutralSurface(): Color = MaterialTheme.colorScheme.surfaceVariant

@Composable
private fun VaultTextPill(label: String, selected: Boolean, onClick: () -> Unit) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val fill = vaultNeutralSurface()
    val animatedFill by animateColorAsState(
        when { selected -> fill; pressed -> fill.copy(alpha = .48f); else -> fill.copy(alpha = 0f) },
        animationSpec = tween<Color>(durationMillis = 120, easing = LinearOutSlowInEasing),
        label = "option capsule"
    )
    Box(
        Modifier.clip(RoundedCornerShape(24.dp)).background(animatedFill)
            .clickable(interactionSource = interaction, indication = null, role = Role.RadioButton, onClick = onClick)
            .semantics { this.selected = selected }.heightIn(min = 48.dp).padding(horizontal = 16.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(label, fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.Medium,
            color = MaterialTheme.colorScheme.onSurface, maxLines = 1)
    }
}

@Composable
private fun VaultChip(label: String, selected: Boolean, modifier: Modifier = Modifier, horizontalPadding: Dp = 12.dp, onClick: () -> Unit) {
    val dark = isSystemInDarkTheme()
    val glyphScale = vaultGlyphScale()
    val icon = when (label) {
        "Все" -> "grid"
        "По сроку" -> "clock"
        "API-ключи" -> "code"
        "Пароли" -> "lock"
        "Telegram" -> "plane"
        "SSH" -> "terminal"
        "VPN" -> "shield"
        "Заметки" -> "note"
        else -> "dots"
    }
    val tint = when (label) {
        "API-ключи" -> if (dark) Color(0xFFFFB57B) else Color(0xFFB45309)
        "Пароли" -> if (dark) Color(0xFF90B9FF) else Color(0xFF355D9B)
        "Telegram" -> if (dark) Color(0xFF77C8ED) else Color(0xFF137EAD)
        "SSH" -> if (dark) Color(0xFFC4AAEF) else Color(0xFF7254A3)
        "VPN" -> if (dark) Color(0xFF89D3A3) else Color(0xFF297746)
        "Заметки" -> if (dark) Color(0xFFEAC780) else Color(0xFF8F6316)
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    // One clipped color transition only: no Material ripple, border/tile flicker,
    // text metrics or layout animation. Compose duration scale remains respected.
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val fill = vaultNeutralSurface()
    val capsule = RoundedCornerShape(24.dp)
    val animatedFill by animateColorAsState(
        when { selected -> fill; pressed -> fill.copy(alpha = .48f); else -> fill.copy(alpha = 0f) },
        animationSpec = tween<Color>(durationMillis = 120, easing = LinearOutSlowInEasing),
        label = "category capsule"
    )
    val tileColor = if (label == "Все") MaterialTheme.colorScheme.onSurface.copy(alpha = .055f) else tint.copy(alpha = .15f)
    Row(
        modifier.clip(capsule).background(animatedFill)
            .clickable(interactionSource = interaction, indication = null, role = Role.Tab, onClick = onClick)
            .semantics { this.selected = selected }
            .heightIn(min = 48.dp).padding(horizontal = horizontalPadding),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterHorizontally)
    ) {
        Box(Modifier.size((24 * glyphScale).dp).background(tileColor, RoundedCornerShape((6 * glyphScale).dp)),
            contentAlignment = Alignment.Center) { VaultIcon(icon, tint = tint, size = 16) }
        Text(label, fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.Medium,
            color = MaterialTheme.colorScheme.onSurface, maxLines = 1)
    }
}

@Composable
private fun VaultServiceGlyph(item: Item, size: Int) {
    val glyphScale = vaultGlyphScale()
    val boxSize = size * glyphScale
    val context = LocalContext.current
    // Use an actual installed application icon only for the recorded and still
    // matching signing identity. No network or broad package visibility.
    val nativeIcon = remember(item.sourceApp, context) {
        item.sourceApp?.takeIf { it.matches(installedIdentity(context, it.packageName)) }?.let { source ->
            runCatching {
                val drawable = context.packageManager.getApplicationIcon(source.packageName).mutate()
                val bitmap = android.graphics.Bitmap.createBitmap(96, 96, android.graphics.Bitmap.Config.ARGB_8888)
                drawable.setBounds(0, 0, 96, 96)
                drawable.draw(android.graphics.Canvas(bitmap))
                bitmap.asImageBitmap()
            }.getOrNull()
        }
    }
    val service = (item.type + " " + item.title + " " + item.website).lowercase()
    val onSurface = MaterialTheme.colorScheme.onSurface
    val isYandex = "yandex" in service || "яндекс" in service || "ya.ru" in service ||
        Regex("(^|[^a-z])ya([^a-z]|$)").containsMatchIn(service)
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
    Surface(shape = RoundedCornerShape((size * .275f * glyphScale).dp), color = vaultNeutralSurface(), modifier = Modifier.size(boxSize.dp)) {
        Box(contentAlignment = Alignment.Center) {
            if (nativeIcon != null) Image(bitmap = nativeIcon, contentDescription = null, modifier = Modifier.size((boxSize * .76f).dp))
            else if (resource != null) Icon(painterResource(resource), contentDescription = null, modifier = Modifier.size((boxSize * .60f).dp), tint = tint)
            else if (isYandex) Surface(shape = CircleShape, color = Color(0xFFFC3F1D), modifier = Modifier.size((boxSize * .64f).dp)) {
                Box(contentAlignment = Alignment.Center) { Text("Я", color = Color.White, fontWeight = FontWeight.Bold, fontSize = (size * .42).sp) }
            }
            else Text(initials, fontSize = (size * .36).sp, fontWeight = FontWeight.SemiBold, color = onSurface)
        }
    }
}

@Composable
private fun ColumnScope.VaultDetailsScreen(item: Item, onClose: () -> Unit, onCopy: (String) -> Boolean, onEdit: () -> Unit, onDelete: () -> Unit) {
    var revealed by remember(item.id) { mutableStateOf(setOf<String>()) }
    var copyTick by remember(item.id) { mutableLongStateOf(0L) }
    var copied by remember(item.id) { mutableStateOf(false) }
    fun activate(key: String, value: String, isSecret: Boolean = true) {
        if (isSecret) revealed = revealed + key
        copied = onCopy(value)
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
    // One grid for the plain detail page: 16dp outside the screen plus this 16dp inset.
    val detailInset = 16.dp
    val glyphScale = vaultGlyphScale()
    Row(Modifier.fillMaxWidth().padding(horizontal = detailInset), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
        Surface(onClick = onClose, modifier = Modifier.size(56.dp).semantics { contentDescription = "Назад" },
            color = Color.Transparent, shape = CircleShape) {
            // Keep the approved glyph's visual position; only expand the hit region.
            Box(contentAlignment = Alignment.CenterStart) {
                VaultIcon("back", tint = MaterialTheme.colorScheme.onSurface, size = 22, modifier = Modifier.offset(x = (-6 * glyphScale).dp))
            }
        }
        TextButton(onEdit, modifier = Modifier.heightIn(min = 48.dp), contentPadding = PaddingValues(0.dp)) {
            Text("Изменить", color = MaterialTheme.colorScheme.onSurface, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
        }
    }
    Column(
        Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = detailInset),
        verticalArrangement = Arrangement.spacedBy(24.dp)
    ) {
        Column(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 8.dp), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            VaultServiceGlyph(item, size = 64)
            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(item.title, fontSize = 24.sp, lineHeight = 28.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center)
                Text(item.category, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 14.sp, lineHeight = 18.sp, textAlign = TextAlign.Center)
            }
        }
        if (item.expires.isNotEmpty()) Text("Действует до ${item.expires}", fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            VaultSecretField(if (item.category == "Пароли") "Пароль" else "Секрет", item.secret, "main" in revealed) { activate("main", item.secret) }
            item.extra.filterValues { it.isNotEmpty() }.forEach { (name, value) ->
                val id = "field:$name"
                // Only explicitly named login/username fields are plain on the authenticated detail screen.
                val isLogin = name.trim().equals("Логин", ignoreCase = true) || name.trim().equals("Username", ignoreCase = true)
                VaultSecretField(name, value, isLogin || id in revealed) { activate(id, value, isSecret = !isLogin) }
            }
            if (item.website.isNotBlank()) {
                VaultSecretField("Сайт", item.website, true) { activate("site", item.website, false) }
            }
        }
        if (copied) Text("Скопировано", fontSize = 12.sp, color = MaterialTheme.colorScheme.primary)
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            VaultMetaRow("Создано", dateLabel(item.createdAt))
            VaultMetaRow("Изменено", dateLabel(item.modifiedAt))
        }
        TextButton(onClick = onDelete,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error),
            contentPadding = PaddingValues(0.dp)) {
            Text("Удалить запись", fontSize = 16.sp)
        }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun VaultDeleteConfirmation(item: Item, onConfirm: () -> Unit, onDismiss: () -> Unit) {
    val dialogSurface = if (isSystemInDarkTheme()) Color(0xFF202020) else Color.White
    AlertDialog(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(24.dp),
        containerColor = dialogSurface,
        tonalElevation = 0.dp,
        title = { Text("Удалить «${item.title}»?", fontSize = 20.sp, lineHeight = 26.sp, fontWeight = FontWeight.SemiBold) },
        text = { Text("Запись будет удалена из хранилища.", fontSize = 15.sp, lineHeight = 21.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) },
        confirmButton = {
            TextButton(onConfirm, modifier = Modifier.heightIn(min = 48.dp),
                colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error)) { Text("Удалить", fontSize = 15.sp) }
        },
        dismissButton = {
            TextButton(onDismiss, modifier = Modifier.heightIn(min = 48.dp),
                colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.onSurface)) { Text("Отмена", fontSize = 15.sp) }
        },
        properties = androidx.compose.ui.window.DialogProperties(securePolicy = androidx.compose.ui.window.SecureFlagPolicy.SecureOn)
    )
}

@Composable
private fun VaultMetaRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(label, modifier = Modifier.weight(1f), fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, modifier = Modifier.weight(1f), fontSize = 14.sp, lineHeight = 18.sp, textAlign = TextAlign.End, color = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun VaultSecretField(label: String, value: String, revealed: Boolean, onActivate: () -> Unit) {
    Surface(onClick = onActivate, modifier = Modifier.fillMaxWidth().semantics { contentDescription = if (revealed) "Копировать: $label" else "Раскрыть и скопировать: $label" }, color = Color.Transparent) {
        Column(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(label, fontSize = 14.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(if (revealed) value else "••••••••", fontSize = 16.sp, lineHeight = 22.sp, letterSpacing = if (revealed) 0.sp else 1.sp)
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
                    "close" -> { moveTo(6f,6f); lineTo(18f,18f); moveTo(18f,6f); lineTo(6f,18f) }
                    "chevron" -> { moveTo(9f, 5f); lineTo(16f, 12f); lineTo(9f, 19f) }
                    "chevron-up" -> { moveTo(6f, 15f); lineTo(12f, 9f); lineTo(18f, 15f) }
                    "chevron-down" -> { moveTo(6f, 9f); lineTo(12f, 15f); lineTo(18f, 9f) }
                    "back" -> { moveTo(15f, 5f); lineTo(8f, 12f); lineTo(15f, 19f) }
                    "grid" -> { moveTo(4f,4f); lineTo(10f,4f); lineTo(10f,10f); lineTo(4f,10f); close(); moveTo(14f,4f); lineTo(20f,4f); lineTo(20f,10f); lineTo(14f,10f); close(); moveTo(4f,14f); lineTo(10f,14f); lineTo(10f,20f); lineTo(4f,20f); close(); moveTo(14f,14f); lineTo(20f,14f); lineTo(20f,20f); lineTo(14f,20f); close() }
                    "clock" -> { moveTo(22f,12f); curveTo(22f,17.5f,17.5f,22f,12f,22f); curveTo(6.5f,22f,2f,17.5f,2f,12f); curveTo(2f,6.5f,6.5f,2f,12f,2f); curveTo(17.5f,2f,22f,6.5f,22f,12f); close(); moveTo(12f,6f); lineTo(12f,12f); lineTo(16f,14f) }
                    "code" -> { moveTo(8.5f,6f); lineTo(3f,12f); lineTo(8.5f,18f); moveTo(15.5f,6f); lineTo(21f,12f); lineTo(15.5f,18f); moveTo(13.5f,4f); lineTo(10.5f,20f) }
                    "terminal" -> { moveTo(3f,5f); lineTo(21f,5f); lineTo(21f,19f); lineTo(3f,19f); close(); moveTo(7f,9f); lineTo(10.5f,12f); lineTo(7f,15f); moveTo(13.5f,15f); lineTo(17.5f,15f) }
                    "note" -> { moveTo(5f,3f); lineTo(15f,3f); lineTo(19f,7f); lineTo(19f,21f); lineTo(5f,21f); close(); moveTo(15f,3f); lineTo(15f,7f); lineTo(19f,7f); moveTo(8f,11f); lineTo(16f,11f); moveTo(8f,15f); lineTo(16f,15f) }
                    "dots" -> { moveTo(5f,12f); lineTo(5.2f,12f); moveTo(11.9f,12f); lineTo(12.1f,12f); moveTo(18.8f,12f); lineTo(19f,12f) }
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
                    "lock" -> { moveTo(6f,10f); lineTo(18f,10f); curveTo(19.5f,10f,20f,11f,20f,12f); lineTo(20f,19f); curveTo(20f,20.5f,19f,21f,18f,21f); lineTo(6f,21f); curveTo(4.5f,21f,4f,20.5f,4f,19f); lineTo(4f,12f); curveTo(4f,10.5f,5f,10f,6f,10f); close(); moveTo(8f,10f); lineTo(8f,7f); curveTo(8f,1.7f,16f,1.7f,16f,7f); lineTo(16f,10f); moveTo(12f,14f); lineTo(12f,17f) }
                    "shield" -> { moveTo(12f,3f); lineTo(20f,6f); lineTo(20f,11f); curveTo(20f,16f,17f,19f,12f,22f); curveTo(7f,19f,4f,16f,4f,11f); lineTo(4f,6f); close(); moveTo(8.5f,12f); lineTo(11f,14.5f); lineTo(16f,9.5f) }
                    "search" -> { moveTo(17f,10f); curveTo(17f,19f,3f,19f,3f,10f); curveTo(3f,1f,17f,1f,17f,10f); close(); moveTo(15.2f,15.2f); lineTo(21f,21f) }
                    "link" -> { moveTo(9f,15f); lineTo(15f,9f); moveTo(7.5f,13.5f); lineTo(5.5f,15.5f); curveTo(2f,19f,5f,22f,8.5f,18.5f); lineTo(12f,15f); moveTo(12f,9f); lineTo(15.5f,5.5f); curveTo(19f,2f,22f,5f,18.5f,8.5f); lineTo(16.5f,10.5f) }
                }
            }
        }.build()
    }
    Icon(vector, contentDescription = null, modifier = modifier.size((size * vaultGlyphScale()).dp), tint = tint)
}
