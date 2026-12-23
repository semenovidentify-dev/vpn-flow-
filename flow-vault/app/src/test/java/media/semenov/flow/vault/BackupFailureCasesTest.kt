package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Test

class BackupFailureCasesTest {
    private val first = Item("same-id", "old title", "dummy", "", category = "Пароли")
    private val next = Item("other-id", "new title", "dummy-other", "")

    @Test fun conflictingBackupDuplicatesAreRejectedAsAWhole() {
        val incoming = listOf(first, first.copy(secret = "different-dummy"), next)
        assertTrue(runCatching { BackupMerge.plan(emptyList(), incoming) }.exceptionOrNull() is BackupMerge.ConflictingIds)
        assertEquals("dummy", first.secret)
    }

    @Test fun exactDuplicateAndExistingConflictAreCountedWithoutOverwrite() {
        val local = listOf(first)
        val incoming = listOf(first.copy(secret = "changed-dummy"), next, next)
        val plan = BackupMerge.plan(local, incoming)
        assertEquals(listOf(next), plan.additions)
        assertEquals(1, plan.identical)
        assertEquals(1, plan.conflicts)
        assertEquals(listOf(first), local)
        assertTrue(BackupMerge.plan(local, listOf(first)).additions.isEmpty())
        assertEquals(1, BackupMerge.plan(local, listOf(first)).identical)
    }

    @Test fun malformedIdsAreRejected() {
        assertTrue(runCatching { BackupMerge.plan(emptyList(), listOf(first.copy(id = ""))) }.isFailure)
        assertTrue(runCatching { BackupMerge.plan(listOf(first, first), emptyList()) }.isFailure)
    }

    @Test fun candidateHeaderAndBoundariesDoNotClaimAuthentication() {
        assertFalse(Backup.isCandidate(byteArrayOf()))
        assertFalse(Backup.isCandidate("FVB1".toByteArray()))
        val headerOnly = ByteArray(48).apply { "FVB1".toByteArray().copyInto(this) }
        assertFalse(Backup.isCandidate(headerOnly))
        val candidate = ByteArray(49).apply { "FVB1".toByteArray().copyInto(this) }
        assertTrue(Backup.isCandidate(candidate))
        assertTrue(runCatching { Backup.open("dummy-password".toCharArray(), candidate) }.isFailure)
        val oversized = ByteArray(Backup.MAX_FILE_BYTES + 1).apply { "FVB1".toByteArray().copyInto(this) }
        assertFalse(Backup.isCandidate(oversized))
        assertTrue(runCatching { Backup.open("dummy-password".toCharArray(), oversized) }.isFailure)
    }

    @Test fun exportAndImportShareExactSizeBoundary() {
        val password = "dummy-limit-password".toCharArray()
        val plain = ByteArray(Backup.MAX_FILE_BYTES - 48) { (it % 19).toByte() }
        try {
            val sealed = Backup.seal(password, plain)
            assertEquals(Backup.MAX_FILE_BYTES, sealed.size)
            assertTrue(Backup.isCandidate(sealed))
            assertArrayEquals(plain, Backup.open(password, sealed))
            assertTrue(runCatching { Backup.seal(password, ByteArray(plain.size + 1)) }.exceptionOrNull() is BackupTooLarge)
            assertTrue(runCatching { Backup.open(password, sealed.copyOf(sealed.size - 1)) }.isFailure)
        } finally { password.fill('\u0000'); plain.fill(0) }
    }
}
