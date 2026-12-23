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
    @Test fun conflictingSameEventIdNeverSilentlyDropsDifferentCredential() {
        assertTrue(runCatching { InboxMerge.shouldAppend(listOf(entry), entry.copy(secret = "changed-dummy")) }.exceptionOrNull() is InboxCollisionFailure)
        assertTrue(runCatching { InboxMerge.shouldAppend(listOf(entry), entry.copy(extra = mapOf("Логин" to "other"))) }.exceptionOrNull() is InboxCollisionFailure)
        assertTrue(runCatching { InboxMerge.shouldAppend(listOf(entry), entry.copy(tags = "Приложение: com.example.other")) }.exceptionOrNull() is InboxCollisionFailure)
        val trusted = TrustedAppIdentity.create("com.example.dummy", listOf("a".repeat(64)))!!
        val changed = TrustedAppIdentity.create("com.example.dummy", listOf("b".repeat(64)))!!
        assertTrue(runCatching { InboxMerge.shouldAppend(listOf(entry.copy(sourceApp = trusted)), entry.copy(sourceApp = changed)) }.exceptionOrNull() is InboxCollisionFailure)
    }

    @Test fun extraMetadataDoesNotCreateDuplicateSameExplicitLogin() {
        val edited = entry.copy(extra = mapOf("Логин" to "dummy", "Комментарий" to "test metadata"))
        val incoming = entry.copy(id = "other-id", extra = mapOf("Username" to "dummy"))
        assertFalse(InboxMerge.shouldAppend(listOf(edited), incoming))
        assertTrue(InboxMerge.shouldAppend(listOf(edited), incoming.copy(extra = mapOf("Username" to "another"))))
    }

    @Test fun ambiguousAliasesNeverGuessAccountEquality() {
        val ambiguous = entry.copy(extra = mapOf("Логин" to "dummy", "Username" to "other"))
        assertTrue(InboxMerge.shouldAppend(listOf(ambiguous), entry.copy(id = "other-id")))
        assertFalse(InboxMerge.shouldAppend(listOf(ambiguous), ambiguous.copy(title = "renamed")))
        assertTrue(runCatching { InboxMerge.shouldAppend(listOf(ambiguous), entry) }.exceptionOrNull() is InboxCollisionFailure)
    }
}
