package media.semenov.flow.vault

import org.junit.After
import org.junit.Assert.*
import org.junit.Test

class QuickImportTest {
    @After fun reset() = PendingImportReview.clear()

    @Test fun suggestsOnlyRecognizedEntireValues() {
        assertEquals("GitHub", QuickImport.suggest("ghp_" + "Z".repeat(36))?.service)
        assertEquals("OpenAI", QuickImport.suggest("sk-proj-" + "X".repeat(60))?.service)
        assertEquals("Claude", QuickImport.suggest("sk-ant-api03-" + "Q".repeat(60))?.service)
        assertEquals("Google API", QuickImport.suggest("AIza" + "A".repeat(35))?.service)
        assertNull(QuickImport.suggest("ghp_"))
        assertNull(QuickImport.suggest("prefix ghp_" + "Z".repeat(36)))
        assertNull(QuickImport.suggest("ordinary-demo-password"))
        assertNull(QuickImport.suggest("sk-proj-" + "X".repeat(4096)))
    }

    @Test fun plainTextKeepsExactInputAndRejectsControlsAndSize() {
        assertEquals("  fake test  ", QuickImport.plainText("  fake test  "))
        assertNull(QuickImport.plainText(null))
        assertNull(QuickImport.plainText("   "))
        assertNull(QuickImport.plainText("a\nb"))
        assertNull(QuickImport.plainText("a\u0000b"))
        assertNull(QuickImport.plainText("X".repeat(4097)))
    }

    @Test fun nativeOriginAndFieldsMustMatchExactly() {
        assertTrue(QuickImport.validPackage("com.example.demo"))
        assertFalse(QuickImport.validPackage("https://example.com"))
        assertFalse(QuickImport.validPackage("com.example/demo"))
        assertTrue(QuickImport.matchesBinding("com.example/A", "com.example/A", "p", "p", "u", "u"))
        assertFalse(QuickImport.matchesBinding("com.example/A", "com.other/A", "p", "p", "u", "u"))
        assertFalse(QuickImport.matchesBinding("com.example/A", "com.example/B", "p", "p", "u", "u"))
        assertFalse(QuickImport.matchesBinding("com.example/A", "com.example/A", "p", "q", "u", "u"))
        assertFalse(QuickImport.matchesBinding("com.example/A", "com.example/A", "p", "p", "u", null))
    }

    @Test fun transientReviewIsOneUseAndExpires() {
        val draft = ImportDraft("fake-only", expiresAt = 200L)
        val token = PendingImportReview.offer(draft)
        assertNull(PendingImportReview.take("wrong", 100L))
        assertSame(draft, PendingImportReview.take(token, 100L))
        assertNull(PendingImportReview.take(token, 100L))
        val stale = PendingImportReview.offer(draft)
        assertNull(PendingImportReview.take(stale, 200L))
        val replaced = PendingImportReview.offer(draft)
        val latest = PendingImportReview.offer(draft)
        PendingImportReview.expire(replaced)
        assertNull(PendingImportReview.take(replaced, 100))
        assertSame(draft, PendingImportReview.take(latest, 100))
        assertEquals("ImportDraft(redacted)", draft.toString())
    }
}
