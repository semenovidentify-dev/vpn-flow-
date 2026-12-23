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
        assertEquals("", item.website)
        assertEquals("", item.createdAt)
        assertEquals("", item.modifiedAt)
    }
    @Test fun keepsExtraFields() {
        val vault = Vault(context)
        val item = vault.decode("""[{"id":"1","title":"t","secret":"s","tags":"","extra":{"a":"b"}}]""".toByteArray())
        assertEquals(item, vault.decode(vault.encode(item)))
    }
    @Test fun keepsWebsiteAndRealMetadata() {
        val vault = Vault(context)
        val v = media.semenov.flow.vault.Item("m1", "Example", "dummy", "", website = "https://example.com",
            createdAt = "2026-01-01T10:00:00Z", modifiedAt = "2026-01-02T10:00:00Z")
        assertEquals(v, vault.decode(vault.encode(listOf(v))).single())
    }
    @Test fun screenIsSecure() {
        ActivityScenario.launch(MainActivity::class.java).use { s ->
            s.onActivity { assertNotEquals(0, it.window.attributes.flags and WindowManager.LayoutParams.FLAG_SECURE) }
        }
    }
    @Test fun launchConsumesAutomaticPromptAndDoesNotExposeItems() {
        ActivityScenario.launch(MainActivity::class.java).use { s ->
            Thread.sleep(1000)
            s.onActivity { activity ->
                val auto = activity.javaClass.getDeclaredField("autoPromptOnResume").apply { isAccessible = true }
                val items = activity.javaClass.getDeclaredField("items\$delegate").apply { isAccessible = true }
                assertFalse(auto.getBoolean(activity))
                assertNull((items.get(activity) as androidx.compose.runtime.MutableState<*>).value)
            }
        }
    }

    @Test fun noInternetPermission() = assertEquals(
        PackageManager.PERMISSION_DENIED, context.checkSelfPermission("android.permission.INTERNET"))
}
