import media.semenov.flow.vault.Backup
import org.junit.Assert.assertArrayEquals
import org.junit.Test

class BackupTest {
    private val data = "test".toByteArray()
    @Test fun roundTrip() {
        val pass = "correct-password".toCharArray()
        assertArrayEquals(data, Backup.open(pass, Backup.seal(pass, data)))
    }
    @Test(expected = javax.crypto.AEADBadTagException::class) fun wrongPassword() {
        Backup.open("wrong-password".toCharArray(), Backup.seal("correct-password".toCharArray(), data))
    }
}
