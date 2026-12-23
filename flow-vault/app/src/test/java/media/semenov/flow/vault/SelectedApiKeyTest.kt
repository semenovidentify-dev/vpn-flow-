package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Test

class SelectedApiKeyTest {
    @Test fun yandexCloudDocumentedShapeIsOnlySuggestion() {
        val dummy = "AQVN" + "D".repeat(36)
        assertEquals("Яндекс", QuickImport.suggest(dummy)?.service)
        assertNull(QuickImport.suggest("https://example.com/"+dummy))
        assertNull(QuickImport.suggest("prefix "+dummy))
        assertNull(QuickImport.suggest("AQVN"+ "D".repeat(10)))
    }
    @Test fun exactDummyYandexAndOuterSelectionWhitespace() {
        val fake = "AQVN" + "TESTONLY" + "0".repeat(28)
        assertEquals(40, fake.length)
        assertEquals("Яндекс", QuickImport.suggest(fake)?.service)
        assertEquals("API-ключи", QuickImport.suggest(fake)?.category)
        assertEquals(fake, QuickImport.selectedText(fake))
        assertEquals(fake, QuickImport.selectedText(" " + fake + " "))
        assertEquals(fake, QuickImport.selectedText("\t" + fake + "\n"))
        assertEquals(fake, QuickImport.selectedText("\u00a0" + fake + "\u00a0"))
        assertEquals(" password ", QuickImport.selectedText(" password "))
        assertNull(QuickImport.selectedText("\npassword"))
        assertNull(QuickImport.suggest(QuickImport.selectedText("key: " + fake)!!))
        assertNull(QuickImport.selectedText(fake + "\u0000"))
        assertNull(QuickImport.selectedText(" ".repeat(4096) + fake))
    }
    @Test fun githubClassicExactAndPartialSelections() {
        val fake = "ghp_" + "TESTONLY" + "0".repeat(28)
        assertEquals(40, fake.length)
        assertEquals("GitHub", QuickImport.suggest(fake)?.service)
        assertEquals("API-ключи", QuickImport.suggest(fake)?.category)
        assertEquals(fake, QuickImport.selectedText(" " + fake + "\n"))
        assertNull(QuickImport.suggest(fake.dropLast(1)))
        assertNull(QuickImport.suggest(fake + "x"))
        assertNull(QuickImport.suggest("ghp_"))
        assertNull(QuickImport.suggest("github_pat_"))
        assertEquals("ghp_123", QuickImport.selectedText("ghp_123"))
        assertNull(QuickImport.suggest(QuickImport.selectedText("token: " + fake)!!))
    }
    @Test fun unknownAndGoogleDoNotClaimServiceIdentity() {
        assertNull(QuickImport.suggest("opaque-fake-test"))
        assertEquals("Google API", QuickImport.suggest("AIza"+"D".repeat(35))?.service)
        assertNull(QuickImport.plainText("fake\ntext"))
    }
}
