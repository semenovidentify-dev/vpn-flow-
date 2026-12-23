package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Test

class InboxMergeTest {
    private val entry = Item("test1", "com.example.dummy", "fake-only", "Приложение: com.example.dummy",
        category = "Пароли", extra = mapOf("Логин" to "dummy"))
    @Test fun crashReplaySameIdDoesNotDuplicate() {
        assertFalse(InboxMerge.shouldAppend(listOf(entry), entry.copy(title = "edited")))
    }
    @Test fun frameworkReplaySameCredentialDoesNotDuplicate() {
        assertFalse(InboxMerge.shouldAppend(listOf(entry), entry.copy(id = "test2")))
    }
    @Test fun appLabelChangeDoesNotDuplicateSameSource() {
        assertFalse(InboxMerge.shouldAppend(listOf(entry), entry.copy(id = "test2", title = "renamed")))
    }
    @Test fun changedSignatureIsNotSameSource() {
        val a = TrustedAppIdentity.create("com.example.dummy", listOf("a".repeat(64)))!!
        val b = TrustedAppIdentity.create("com.example.dummy", listOf("b".repeat(64)))!!
        assertTrue(InboxMerge.shouldAppend(listOf(entry.copy(sourceApp = a)), entry.copy(id = "test2", sourceApp = b)))
    }
    @Test fun changedPasswordOrAccountDoesNotOverwrite() {
        assertTrue(InboxMerge.shouldAppend(listOf(entry), entry.copy(id = "test2", secret = "fake-new")))
        assertTrue(InboxMerge.shouldAppend(listOf(entry), entry.copy(id = "test3", extra = mapOf("Логин" to "dummy-other"))))
        assertTrue(InboxMerge.shouldAppend(listOf(entry), entry.copy(id = "test4", tags = "Приложение: com.example.other")))
    }
}
