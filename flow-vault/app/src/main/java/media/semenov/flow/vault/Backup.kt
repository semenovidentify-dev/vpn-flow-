package media.semenov.flow.vault

import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/** FVB1: соль 16 байт + Box. Версия задаёт KDF: PBKDF2-HMAC-SHA256, 600000 итераций. */
object Backup {
    private val magic = "FVB1".toByteArray()
    private fun key(password: CharArray, salt: ByteArray): SecretKeySpec {
        val spec = PBEKeySpec(password, salt, 600_000, 256)
        try {
            val derived = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
            try { return SecretKeySpec(derived, "AES") } finally { derived.fill(0) }
        } finally { spec.clearPassword() }
    }
    fun seal(password: CharArray, plain: ByteArray): ByteArray {
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        return magic + salt + Box.seal(key(password, salt), plain)
    }
    fun open(password: CharArray, data: ByteArray): ByteArray {
        require(data.size > 48 && data.copyOf(4).contentEquals(magic)) { "Неизвестный формат" }
        return Box.open(key(password, data.copyOfRange(4, 20)), data.copyOfRange(20, data.size))
    }
}
