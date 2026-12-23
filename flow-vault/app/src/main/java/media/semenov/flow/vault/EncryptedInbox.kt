package media.semenov.flow.vault

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyInfo
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.*
import java.security.*
import java.security.spec.MGF1ParameterSpec
import java.security.spec.X509EncodedKeySpec
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.OAEPParameterSpec
import javax.crypto.spec.PSource
import javax.crypto.spec.SecretKeySpec

/** Save-only ciphertext inbox. Same-process service/activity; all modifications serialized. */
internal class InboxAckFailure : Exception("Inbox acknowledgement failed")

internal class EncryptedInbox(context: Context) {
    private val app = context.applicationContext
    private val queue = AtomicFile(File(app.noBackupFilesDir, "native-inbox-v1.bin"))
    private val state = app.getSharedPreferences("native-inbox-v1", Context.MODE_PRIVATE)
    private fun store() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    private fun publicKey(): PublicKey {
        val store = store()
        check(store.getKey(ALIAS, null) is PrivateKey)
        val der = requireNotNull(store.getCertificate(ALIAS)).publicKey.encoded
        return KeyFactory.getInstance("RSA").generatePublic(X509EncodedKeySpec(der))
    }
    private fun keyFingerprint(key: PublicKey) =
        MessageDigest.getInstance("SHA-256").digest(key.encoded).joinToString("") { "%02x".format(it.toInt() and 255) }
    private fun readyKey(): PublicKey = publicKey().also {
        check(state.getString("ready", null) == keyFingerprint(it))
    }
    fun ready(): Boolean = synchronized(LOCK) { runCatching { readyKey(); true }.getOrDefault(false) }
    fun canAccept(): Boolean = synchronized(LOCK) {
        runCatching { readyKey(); readQueue().size < MAX_ENTRIES }.getOrDefault(false)
    }
    /** Called only after successful normal foreground biometric/device credential authentication.
     * Never regenerate a missing key while ciphertext exists. No secret bytes in preferences. */
    fun provisionAfterUnlock() = synchronized(LOCK) {
        check(state.edit().remove("ready").commit())
        val store = store()
        if (!store.containsAlias(ALIAS)) {
            check(readQueue().isEmpty())
            KeyPairGenerator.getInstance("RSA", "AndroidKeyStore").apply {
                initialize(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_DECRYPT)
                    .setKeySize(2048).setDigests(KeyProperties.DIGEST_SHA256)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_RSA_OAEP)
                    .setUserAuthenticationRequired(true)
                    .setUserAuthenticationParameters(300, KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL)
                    .build())
            }.generateKeyPair()
        }
        val privateKey = store.getKey(ALIAS, null) as? PrivateKey ?: error("Missing inbox key")
        val info = KeyFactory.getInstance("RSA", "AndroidKeyStore").getKeySpec(privateKey, KeyInfo::class.java)
        check(info.isUserAuthenticationRequired)
        check(info.userAuthenticationValidityDurationSeconds == 300)
        val key = publicKey()
        val test = ByteArray(32).also { SecureRandom().nextBytes(it) }
        val id = UUID.randomUUID().toString()
        val recovered = open(id, seal(id, test, key))
        try {
            check(MessageDigest.isEqual(test, recovered))
            check(state.edit().putString("ready", keyFingerprint(key)).commit())
            nativeSaveDiagnostic(app, NativeSaveStage.INBOX_READY)
        } finally { test.fill(0); recovered.fill(0) }
    }
    private data class Envelope(val id: String, val bytes: ByteArray)
    private fun validId(id: String) = runCatching { UUID.fromString(id).toString() == id }.getOrDefault(false)
    private fun readQueue(): List<Envelope> {
        if (!AtomicStorageState.hasCommitted(queue.baseFile)) return emptyList()
        return DataInputStream(BufferedInputStream(queue.openRead())).use { input ->
            require(queue.baseFile.length() <= MAX_FILE)
            require(input.readInt() == MAGIC)
            val count = input.readInt(); require(count in 0..MAX_ENTRIES)
            val seen = hashSetOf<String>()
            val entries = List(count) {
                val id = input.readUTF(); require(validId(id) && seen.add(id))
                val size = input.readInt(); require(size in 285..MAX_ENVELOPE)
                Envelope(id, ByteArray(size).also { input.readFully(it) })
            }
            require(input.read() == -1); entries
        }
    }
    private fun writeQueue(entries: List<Envelope>) {
        val out = queue.startWrite()
        try {
            val data = DataOutputStream(out)
            data.writeInt(MAGIC); data.writeInt(entries.size)
            for (entry in entries) { data.writeUTF(entry.id); data.writeInt(entry.bytes.size); data.write(entry.bytes) }
            data.flush(); out.fd.sync(); queue.finishWrite(out)
        } catch (e: Exception) { queue.failWrite(out); throw e }
        // Some AtomicFile failures may only be logged by Android. Read back the
        // exact ciphertext before reporting the OS save as successful.
        val actual = readQueue()
        check(actual.size == entries.size && actual.zip(entries).all { (a, b) ->
            a.id == b.id && a.bytes.contentEquals(b.bytes)
        }) { "Inbox write verification failed" }
    }
    private fun seal(id: String, plain: ByteArray, public: PublicKey): ByteArray {
        require(plain.size in 1..MAX_ENVELOPE-300)
        val secret = ByteArray(32).also { SecureRandom().nextBytes(it) }
        try {
            val wrapped = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding").apply {
                init(Cipher.ENCRYPT_MODE, public, OAEP)
            }.doFinal(secret)
            check(wrapped.size == 256)
            val iv = ByteArray(12).also { SecureRandom().nextBytes(it) }
            val gcm = Cipher.getInstance("AES/GCM/NoPadding").apply {
                init(Cipher.ENCRYPT_MODE, SecretKeySpec(secret, "AES"), GCMParameterSpec(128, iv))
                updateAAD(id.toByteArray(Charsets.US_ASCII))
            }
            return wrapped + iv + gcm.doFinal(plain)
        } finally { secret.fill(0) }
    }
    private fun open(id: String, data: ByteArray): ByteArray {
        require(data.size in 285..MAX_ENVELOPE)
        val key = store().getKey(ALIAS, null) as? PrivateKey ?: error("Missing inbox key")
        val secret = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding").apply {
            init(Cipher.DECRYPT_MODE, key, OAEP)
        }.doFinal(data, 0, 256)
        try {
            require(secret.size == 32)
            return Cipher.getInstance("AES/GCM/NoPadding").apply {
                init(Cipher.DECRYPT_MODE, SecretKeySpec(secret, "AES"), GCMParameterSpec(128, data, 256, 12))
                updateAAD(id.toByteArray(Charsets.US_ASCII))
            }.doFinal(data, 268, data.size-268)
        } finally { secret.fill(0) }
    }
    /** Invoked exclusively in OS-consented onSaveRequest. No private decrypt or vault read. */
    fun enqueue(id: String, item: Item) = synchronized(LOCK) {
        require(validId(id) && item.id == id && item.category == "Пароли")
        val key = readyKey()
        val previous = readQueue()
        // A background provider cannot decrypt the existing envelope to prove an
        // identical repeat. Preserve the first ciphertext; do not falsely acknowledge another value.
        if (previous.any { it.id == id }) throw InboxAlreadyQueued()
        check(previous.size < MAX_ENTRIES)
        val plain = Vault(app).encode(listOf(item))
        try {
            writeQueue(previous + Envelope(id, seal(id, plain, key)))
            nativeSaveDiagnostic(app, NativeSaveStage.INBOX_QUEUED)
        } finally { plain.fill(0) }
    }
    /** After normal auth only. Commit encrypted vault BEFORE acknowledging queue.
     * Replayed event IDs remain stable across crash after commit, before queue clear. */
    fun drainAfterUnlock(vault: Vault): List<Item> = synchronized(LOCK) { vault.transaction {
        // Serialize the complete vault load/merge/save/readback transaction with all Vault instances.
        val existing = vault.load()
        val entries = readQueue()
        if (entries.isEmpty()) return@transaction existing
        val next = existing.toMutableList()
        for (entry in entries) {
            // Authenticate every envelope, even an apparent same-ID replay.
            val plain = open(entry.id, entry.bytes)
            val item = try { vault.decode(plain).single() } finally { plain.fill(0) }
            require(item.id == entry.id && item.category == "Пароли")
            try {
                if (InboxMerge.shouldAppend(next, item)) next.add(item)
            } catch (e: InboxCollisionFailure) {
                // No queue ACK or vault write. Stop advertising readiness until a
                // subsequent successful authenticated drain can resolve the collision.
                check(state.edit().remove("ready").commit()) { "Unable to suspend conflicted inbox" }
                throw e
            }
        }
        if (next != existing) {
            vault.save(next)
            // Read back the authenticated encrypted database before clearing the inbox.
            check(vault.load() == next) { "Vault write verification failed" }
        }
        // Atomic empty queue; if this fails, lock the UI and retry before permitting edits.
        try { writeQueue(emptyList()) } catch (_: Exception) { throw InboxAckFailure() }
        nativeSaveDiagnostic(app, NativeSaveStage.INBOX_DRAINED)
        next.toList()
    } }
    companion object {
        private val LOCK = Any()
        private const val ALIAS = "flow_vault_inbox_rsa_v1"
        private const val MAGIC = 0x46564931
        private const val MAX_ENTRIES = 32
        private const val MAX_ENVELOPE = 48 * 1024
        private const val MAX_FILE = MAX_ENTRIES * (MAX_ENVELOPE + 64L) + 8L
        private val OAEP = OAEPParameterSpec("SHA-256", "MGF1", MGF1ParameterSpec.SHA1, PSource.PSpecified.DEFAULT)
    }
}
