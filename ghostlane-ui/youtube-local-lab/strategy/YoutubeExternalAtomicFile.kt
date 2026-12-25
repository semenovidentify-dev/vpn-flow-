package org.olcbox.app.vpn

import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.NoSuchFileException
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.StandardOpenOption

/**
 * JVM/Linux atomic persistence adapter, intended for app-private same-directory storage.
 * Single writer under the existing service coordinator. Android device filesystem semantics
 * and directory fsync must be verified before wiring the feature; no non-atomic fallback.
 */
internal class YoutubeExternalAtomicFile(private val path: Path) : ExternalStoreBackend {
    private val target = path.toAbsolutePath().normalize()
    private val directory = target.parent ?: error("Store needs a private parent directory")
    companion object { private val COMMIT_LOCK=Any() }

    override fun read(): ByteArray? {
        try {
            FileChannel.open(target, StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS).use { file ->
                val size = file.size()
                require(size in 1..ExternalStoreCodec.MAX_RECORD_BYTES.toLong())
                val data = ByteArray(size.toInt())
                val buffer = ByteBuffer.wrap(data)
                while (buffer.hasRemaining()) require(file.read(buffer) > 0)
                require(file.read(ByteBuffer.allocate(1)) == -1)
                return data
            }
        } catch (_: NoSuchFileException) {
            // Missing directory is not an ordinary first-use missing record.
            require(Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS))
            return null
        }
    }

    // Distinct adapters for the same app-private file share a process-wide
    // transaction boundary. Atomic move alone does not prevent lost updates.
    override fun compareAndWrite(expected: ByteArray?, bytes: ByteArray): Boolean = synchronized(COMMIT_LOCK) {
        if (!sameExternalRecord(read(),expected)) false else { replace(bytes); true }
    }

    override fun write(bytes: ByteArray): Unit = synchronized(COMMIT_LOCK) { replace(bytes) }

    private fun replace(bytes: ByteArray) {
        require(bytes.size in 1..ExternalStoreCodec.MAX_RECORD_BYTES)
        require(Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS))
        // Preflight directory fsync. If unsupported, fail before any replacement.
        var replaced = false
        var attemptedMove = false
        var temp: Path? = null
        try {
            FileChannel.open(directory, StandardOpenOption.READ).use { dir ->
                dir.force(true)
                val pending = Files.createTempFile(directory, ".external-strategy-", ".pending")
                temp = pending
                FileChannel.open(pending, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING).use { file ->
                    val buffer = ByteBuffer.wrap(bytes)
                    while (buffer.hasRemaining()) require(file.write(buffer) > 0)
                    file.force(true)
                }
                // Files.move with ATOMIC_MOVE must never silently become copy-and-delete.
                attemptedMove = true
                Files.move(pending, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
                replaced = true
                dir.force(true)
            }
        } catch (e: Exception) {
            // A failure after entering the atomic-move boundary or on close/fsync may leave
            // the new record visible. Disable external activation rather than claim success.
            if (replaced || (attemptedMove && e !is AtomicMoveNotSupportedException))
                throw ExternalCommitUncertain(e)
            throw e
        } finally {
            // Cleanup failure cannot change the true commit outcome.
            if (!replaced) temp?.let { runCatching { Files.deleteIfExists(it) } }
        }
    }
}
