package media.semenov.flow.vault

import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Формат: 12 байт IV + шифртекст с тегом. IV создаёт провайдер при каждом шифровании. */
object Box {
    private const val MODE = "AES/GCM/NoPadding"
    fun seal(key: SecretKey, plain: ByteArray): ByteArray {
        val c = Cipher.getInstance(MODE).apply { init(Cipher.ENCRYPT_MODE, key) }
        return c.iv + c.doFinal(plain)
    }
    fun open(key: SecretKey, data: ByteArray): ByteArray {
        require(data.size >= 28) { "Invalid ciphertext" }
        val c = Cipher.getInstance(MODE).apply { init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, data, 0, 12)) }
        return c.doFinal(data, 12, data.size - 12)
    }
}
