import media.semenov.flow.vault.Box
import org.junit.Assert.*
import org.junit.Test
import javax.crypto.KeyGenerator

class BoxTest {
    private val key = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
    @Test fun roundTripAndUniqueIv() {
        val a = Box.seal(key, "test".toByteArray()); val b = Box.seal(key, "test".toByteArray())
        assertEquals("test", String(Box.open(key, a)))
        assertFalse(a.copyOf(12).contentEquals(b.copyOf(12)))
    }
    @Test(expected = javax.crypto.AEADBadTagException::class) fun tamperingDetected() {
        val a = Box.seal(key, "test".toByteArray()); a[a.lastIndex] = (a.last().toInt() xor 1).toByte()
        Box.open(key, a)
    }
}
