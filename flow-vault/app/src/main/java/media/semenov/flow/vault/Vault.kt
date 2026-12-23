package media.semenov.flow.vault

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

data class Item(val id: String, val title: String, val secret: String, val tags: String, val category: String = "Прочее", val favorite: Boolean = false,
    val type: String = "Своя", val extra: Map<String, String> = emptyMap(), val expires: String = "",
    val website: String = "", val createdAt: String = "", val modifiedAt: String = "",
    val sourceApp: TrustedAppIdentity? = null) {
    override fun toString(): String = "Item(redacted)"
}

/** Only genuine record edits change modifiedAt; legacy creation dates remain unknown. */
fun Item.withSaveMetadata(previous: Item?, timestamp: String = java.time.Instant.now().toString()): Item {
    if (previous == null) return copy(createdAt = timestamp, modifiedAt = timestamp)
    val candidate = copy(createdAt = previous.createdAt, modifiedAt = previous.modifiedAt)
    return if (candidate == previous) previous else candidate.copy(modifiedAt = timestamp)
}

class Vault(context: Context) {
    private val file = AtomicFile(File(context.noBackupFilesDir, "vault.bin"))

    private fun key(create: Boolean): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as SecretKey?)?.let { return it }
        check(create) { "Ключ хранилища утрачен" }
        val spec = KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .setUserAuthenticationRequired(true)
            .setUserAuthenticationParameters(300, KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL)
            .build()
        return KeyGenerator.getInstance("AES", "AndroidKeyStore").apply { init(spec) }.generateKey()
    }

    /** All Vault instances and the inbox merge share one process lock. The inbox
     * takes its own lock before this one; no Vault method acquires the inbox lock. */
    internal fun <T> transaction(block: () -> T): T = synchronized(FILE_LOCK) { block() }

    /** Бросает исключение при повреждении: пустой список вместо ошибки привёл бы к потере данных. */
    fun load(): List<Item> = transaction {
        if (!AtomicStorageState.hasCommitted(file.baseFile)) return@transaction emptyList()
        val plain = Box.open(key(false), file.readFully())
        try { decode(plain).also(::checkUniqueIds) } finally { plain.fill(0) }
    }

    fun save(items: List<Item>) = transaction {
        checkUniqueIds(items)
        val hasCommitted = AtomicStorageState.hasCommitted(file.baseFile)
        val plain = encode(items)
        val data = try { Box.seal(key(!hasCommitted), plain) } finally { plain.fill(0) }
        val out = file.startWrite()
        try { out.write(data); out.fd.sync(); file.finishWrite(out) } catch (e: Exception) { file.failWrite(out); throw e }
        // AtomicFile may log a sync/rename failure without throwing. Never report
        // success until the committed ciphertext reads back byte-for-byte.
        check(file.readFully().contentEquals(data)) { "Vault write verification failed" }
    }

    private fun checkUniqueIds(items: List<Item>) {
        require(items.all { it.id.isNotBlank() } && items.map { it.id }.distinct().size == items.size) { "Invalid or duplicate record ID" }
    }

    fun encode(items: List<Item>): ByteArray = JSONArray(items.map {
        JSONObject().put("id", it.id).put("title", it.title).put("secret", it.secret).put("tags", it.tags)
            .put("category", it.category).put("favorite", it.favorite)
            .put("type", it.type).put("expires", it.expires).put("extra", JSONObject(it.extra))
            .put("website", it.website).put("createdAt", it.createdAt).put("modifiedAt", it.modifiedAt)
            .put("sourceApp", it.sourceApp?.let { app -> JSONObject().put("package", app.packageName)
                .put("certificates", JSONArray(app.certificates)) } ?: JSONObject.NULL)
    }).toString().toByteArray()

    fun decode(bytes: ByteArray): List<Item> {
        val json = JSONArray(String(bytes))
        return List(json.length()) { i ->
            json.getJSONObject(i).run {
                fun requiredText(name: String): String = get(name) as? String
                    ?: error("Invalid required record field")
                val id = requiredText("id")
                require(id.isNotBlank()) { "Invalid record ID" }
                Item(id, requiredText("title"), requiredText("secret"), requiredText("tags"),
                    optString("category", "Прочее"), optBoolean("favorite"),
                    optString("type", "Своя"),
                    optJSONObject("extra")?.let { o -> o.keys().asSequence().associateWith { key -> (o.get(key) as? String) ?: error("Invalid extra record field") } } ?: emptyMap(),
                    optString("expires"), optString("website"), optString("createdAt"), optString("modifiedAt"),
                    (optJSONObject("sourceApp") ?: optJSONObject("trustedApp"))?.let { app ->
                        runCatching {
                            val certs = app.getJSONArray("certificates")
                            if (certs.length() !in 1..16) null else TrustedAppIdentity.create(
                                app.getString("package"), List(certs.length()) { certs.getString(it) })
                        }.getOrNull()
                    })
            }
        }
    }

    private companion object { const val ALIAS = "flow_vault_v1"; val FILE_LOCK = Any() }
}
