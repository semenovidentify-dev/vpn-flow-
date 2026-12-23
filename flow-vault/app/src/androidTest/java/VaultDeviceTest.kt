import android.content.pm.PackageManager
import android.content.ComponentName
import android.content.Intent
import android.view.View
import media.semenov.flow.vault.VaultAutofillService
import media.semenov.flow.vault.ShareImportActivity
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
        assertNull(item.sourceApp)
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
    @Test fun roundTripsSourceIdentityAndRejectsMalformedProvenance() {
        val vault = Vault(context)
        val app = media.semenov.flow.vault.TrustedAppIdentity.create("com.example.fixture", listOf("a".repeat(64)))!!
        val record = media.semenov.flow.vault.Item("m2", "Fake", "test-only", "", category = "Пароли", sourceApp = app)
        assertEquals(record, vault.decode(vault.encode(listOf(record))).single())
        val bad = """[{"id":"m3","title":"Fake","secret":"test-only","tags":"","sourceApp":{"package":"com.example.fixture","certificates":["invalid"]}}]"""
        assertNull(vault.decode(bad.toByteArray()).single().sourceApp)
    }
    @Test fun screenIsSecure() {
        ActivityScenario.launch(MainActivity::class.java).use { s ->
            s.onActivity {
                assertNotEquals(0, it.window.attributes.flags and WindowManager.LayoutParams.FLAG_SECURE)
                assertEquals(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS, it.window.decorView.importantForAutofill)
            }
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

    @Suppress("DEPRECATION")
    @Test fun saveOnlyServiceRequiresSystemBindingAndShareIsExplicit() {
        val service = context.packageManager.getServiceInfo(ComponentName(context, VaultAutofillService::class.java), 0)
        assertTrue(service.exported)
        assertEquals("android.permission.BIND_AUTOFILL_SERVICE", service.permission)
        val targets = context.packageManager.queryIntentActivities(Intent(Intent.ACTION_SEND).setType("text/plain").setPackage(context.packageName), 0)
        assertTrue(targets.any { it.activityInfo.name == ShareImportActivity::class.java.name })
        assertFalse(targets.any { it.activityInfo.name == MainActivity::class.java.name })
        val processTargets = context.packageManager.queryIntentActivities(
            Intent(Intent.ACTION_PROCESS_TEXT).setType("text/plain").setPackage(context.packageName), 0)
        assertTrue(processTargets.any { it.activityInfo.name == ShareImportActivity::class.java.name })
        assertFalse(processTargets.any { it.activityInfo.name == MainActivity::class.java.name })
    }

    @Test fun noInternetPermission() = assertEquals(
        PackageManager.PERMISSION_DENIED, context.checkSelfPermission("android.permission.INTERNET"))
}
