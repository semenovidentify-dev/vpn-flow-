import android.content.pm.PackageManager
import android.view.WindowManager
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import media.semenov.flow.vault.MainActivity
import media.semenov.flow.vault.Vault
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class VaultDeviceTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun readsVersion01Records() {
        val old = """[{"id":"1","title":"t","secret":"s","tags":""}]"""
        val item = Vault(context).decode(old.toByteArray()).single()
        assertEquals("s", item.secret)
        assertTrue(item.extra.isEmpty())
    }
    @Test fun keepsExtraFields() {
        val vault = Vault(context)
        val item = vault.decode("""[{"id":"1","title":"t","secret":"s","tags":"","extra":{"a":"b"}}]""".toByteArray())
        assertEquals(item, vault.decode(vault.encode(item)))
    }
    @Test fun screenIsSecure() {
        ActivityScenario.launch(MainActivity::class.java).use { s ->
            s.onActivity { assertNotEquals(0, it.window.attributes.flags and WindowManager.LayoutParams.FLAG_SECURE) }
        }
    }
    @Test fun noInternetPermission() = assertEquals(
        PackageManager.PERMISSION_DENIED, context.checkSelfPermission("android.permission.INTERNET"))
}
