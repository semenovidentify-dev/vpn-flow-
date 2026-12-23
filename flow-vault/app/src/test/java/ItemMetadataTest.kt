import media.semenov.flow.vault.Item
import media.semenov.flow.vault.withSaveMetadata
import org.junit.Assert.*
import org.junit.Test

class ItemMetadataTest {
    private val t1 = "2026-01-01T10:00:00Z"
    private val t2 = "2026-01-02T10:00:00Z"
    private val draft = Item("id", "Example", "dummy", "", website = "https://example.com")

    @Test fun newRecordsGetRealSaveTime() {
        val item = draft.withSaveMetadata(null, t1)
        assertEquals(t1, item.createdAt)
        assertEquals(t1, item.modifiedAt)
    }

    @Test fun unchangedSavePreservesDates() {
        val item = draft.withSaveMetadata(null, t1)
        assertEquals(item, item.withSaveMetadata(item, t2))
    }

    @Test fun editedRecordRetainsCreationAndUpdatesModification() {
        val item = draft.withSaveMetadata(null, t1)
        val changed = item.copy(website = "https://example.org").withSaveMetadata(item, t2)
        assertEquals(t1, changed.createdAt)
        assertEquals(t2, changed.modifiedAt)
    }

    @Test fun legacyCreationRemainsUnknown() {
        val changed = draft.copy(title = "Edited").withSaveMetadata(draft, t2)
        assertEquals("", changed.createdAt)
        assertEquals(t2, changed.modifiedAt)
    }

    @Test fun favoriteToggleDoesNotTouchTimestamps() {
        val item = draft.withSaveMetadata(null, t1)
        val favorite = item.copy(favorite = true)
        assertEquals(t1, favorite.createdAt)
        assertEquals(t1, favorite.modifiedAt)
    }
}
