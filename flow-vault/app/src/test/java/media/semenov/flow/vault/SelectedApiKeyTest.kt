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
    @Test fun unknownAndGoogleDoNotClaimServiceIdentity() {
        assertNull(QuickImport.suggest("opaque-fake-test"))
        assertEquals("Google API", QuickImport.suggest("AIza"+"D".repeat(35))?.service)
        assertNull(QuickImport.plainText("fake\ntext"))
    }
}
