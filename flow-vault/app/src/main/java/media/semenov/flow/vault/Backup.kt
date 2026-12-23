package media.semenov.flow.vault

import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/** FVB1: соль 16 байт + Box. Версия задаёт KDF: PBKDF2-HMAC-SHA256, 600000 итераций. */
internal class BackupTooLarge : Exception("Backup exceeds size limit")

object Backup {
    const val MAX_FILE_BYTES = 5_000_000
    private const val OVERHEAD_BYTES = 48 // magic(4) + salt(16) + GCM IV(12) + tag(16)
    private val magic = "FVB1".toByteArray()
    fun isCandidate(data: ByteArray): Boolean = data.size in (OVERHEAD_BYTES + 1)..MAX_FILE_BYTES &&
        data.copyOf(magic.size).contentEquals(magic)
    private fun key(password: CharArray, salt: ByteArray): SecretKeySpec {
        val spec = PBEKeySpec(password, salt, 600_000, 256)
        try {
            val derived = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
            try { return SecretKeySpec(derived, "AES") } finally { derived.fill(0) }
        } finally { spec.clearPassword() }
    }
    fun seal(password: CharArray, plain: ByteArray): ByteArray {
        require(plain.isNotEmpty()) { "Empty backup payload" }
        if (plain.size > MAX_FILE_BYTES - OVERHEAD_BYTES) throw BackupTooLarge()
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        return (magic + salt + Box.seal(key(password, salt), plain)).also {
            check(isCandidate(it)) { "Unexpected backup format" }
        }
    }
    fun open(password: CharArray, data: ByteArray): ByteArray {
        require(isCandidate(data)) { "Неизвестный формат или размер копии" }
        return Box.open(key(password, data.copyOfRange(4, 20)), data.copyOfRange(20, data.size))
    }
}
