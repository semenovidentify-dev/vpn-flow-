package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class StorageAndClipboardAuditTest {
    @get:Rule val directory = TemporaryFolder()

    @Test fun interruptedFirstWriteIsNeverTreatedAsEmpty() {
        val base = File(directory.root, "vault.bin")
        assertFalse(AtomicStorageState.hasCommitted(base))
        val incomplete = File(base.path + ".new")
        val marker = byteArrayOf(1, 2, 3)
        incomplete.writeBytes(marker)
        assertTrue(runCatching { AtomicStorageState.hasCommitted(base) }.isFailure)
        assertArrayEquals(marker, incomplete.readBytes())
        assertFalse(base.exists())
        base.writeBytes(byteArrayOf(4, 5))
        assertTrue(AtomicStorageState.hasCommitted(base))
        assertArrayEquals(marker, incomplete.readBytes())
    }

    @Test fun legacyBackupIsACommittedRecoveryCandidate() {
        val base = File(directory.root, "queue.bin")
        val backup = File(base.path + ".bak")
        backup.writeBytes(byteArrayOf(5, 6))
        assertTrue(AtomicStorageState.hasCommitted(base))
        assertFalse(base.exists())
        assertArrayEquals(byteArrayOf(5, 6), backup.readBytes())
    }

    @Test fun clipboardLeaseRetriesWhenAccessDeniedAndNeverClearsForeignClip() {
        val lease = ClipboardLease()
        lease.remember("owned", 30_000)
        assertFalse(lease.due(29_999))
        assertNull(lease.ownedExpiredLabel(29_999, "owned"))
        assertNull(lease.ownedExpiredLabel(30_000, null))
        assertTrue(lease.due(31_000))
        assertEquals("owned", lease.ownedExpiredLabel(31_000, "owned"))
        lease.cleared("owned")
        assertFalse(lease.due(40_000))
        lease.remember("new", 60_000)
        assertNull(lease.ownedExpiredLabel(61_000, "foreign"))
        assertFalse(lease.due(62_000))
    }

    @Test fun replacementCopyKeepsItsOwnDeadline() {
        val lease = ClipboardLease()
        lease.remember("first", 30_000)
        lease.remember("second", 45_000)
        assertFalse(lease.due(30_000))
        assertNull(lease.ownedExpiredLabel(30_000, "second"))
        lease.cleared("first") // old callback cannot revoke the new clip lease
        assertEquals("second", lease.ownedExpiredLabel(45_000, "second"))
    }

    @Test fun backupWrongPasswordAndCiphertextTamperFailClosed() {
        val password = "dummy-audit-password".toCharArray()
        val plain = "dummy-audit-backup".toByteArray()
        val sealed = Backup.seal(password, plain)
        assertArrayEquals(plain, Backup.open(password, sealed))
        val wrong = "not-the-password".toCharArray()
        try { assertTrue(runCatching { Backup.open(wrong, sealed) }.isFailure) } finally { wrong.fill('\u0000') }
        val damaged = sealed.copyOf().apply { this[lastIndex] = (this[lastIndex].toInt() xor 1).toByte() }
        assertTrue(runCatching { Backup.open(password, damaged) }.isFailure)
        assertArrayEquals(plain, Backup.open(password, sealed))
        password.fill('\u0000')
        plain.fill(0)
    }
}
