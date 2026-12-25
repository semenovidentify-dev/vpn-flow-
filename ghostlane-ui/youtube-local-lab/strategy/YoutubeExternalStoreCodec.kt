package org.olcbox.app.vpn

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream
import java.security.MessageDigest

/** Compact bounded local record with corruption check (not a signature or rooted-device trust boundary). */
internal object ExternalStoreCodec {
    const val MAX_RECORD_BYTES = 16_384
    private const val MAGIC = 0x4f455331 // OES1
    private const val DIGEST_BYTES = 32

    fun encode(snapshot: ExternalStoreSnapshot): ByteArray {
        validate(snapshot)
        val body = ByteArrayOutputStream()
        DataOutputStream(body).use { out ->
            out.writeInt(MAGIC)
            out.writeByte(if (snapshot.highWater == null) 0 else 1)
            snapshot.highWater?.let { writeOrigin(out, it) }
            out.writeLong(snapshot.lastCheckedEpochSeconds ?: -1L)
            out.writeInt(snapshot.networks.size)
            snapshot.networks.forEach { (key, history) ->
                out.writeUTF(key)
                writeWorking(out, history.current)
                out.writeByte(if (history.previous == null) 0 else 1)
                history.previous?.let { writeWorking(out, it) }
            }
        }
        val payload = body.toByteArray()
        val envelope = payload + MessageDigest.getInstance("SHA-256").digest(payload)
        require(envelope.size <= MAX_RECORD_BYTES)
        return envelope
    }

    fun decode(encoded: ByteArray): ExternalStoreSnapshot? = try {
        require(encoded.size in (DIGEST_BYTES + 17)..MAX_RECORD_BYTES)
        val body = encoded.copyOf(encoded.size - DIGEST_BYTES)
        val expected = encoded.copyOfRange(body.size, encoded.size)
        require(MessageDigest.isEqual(expected, MessageDigest.getInstance("SHA-256").digest(body)))
        DataInputStream(ByteArrayInputStream(body)).use { input ->
            require(input.readInt() == MAGIC)
            fun flag(): Boolean = input.readUnsignedByte().also { require(it in 0..1) } == 1
            val highWater = if (flag()) readOrigin(input) else null
            val lastChecked = input.readLong()
            require(lastChecked == -1L || ExternalStoreRules.validEpoch(lastChecked))
            val count = input.readInt()
            require(count in 0..ExternalStoreRules.MAX_NETWORKS)
            val entries = LinkedHashMap<String, ExternalNetworkHistory>()
            repeat(count) {
                val key = input.readUTF()
                require(ExternalStoreRules.validKey(key) && key !in entries)
                val current = readWorking(input)
                val previous = if (flag()) readWorking(input) else null
                entries[key] = ExternalNetworkHistory(current, previous)
            }
            require(input.available() == 0)
            ExternalStoreSnapshot(highWater, lastChecked.takeIf { it > 0L }, entries.toMap()).also(::validate)
        }
    } catch (_: Exception) { null }

    private fun validate(s: ExternalStoreSnapshot) {
        val high = s.highWater
        require((high == null) == (s.lastCheckedEpochSeconds == null))
        require(s.lastCheckedEpochSeconds == null || ExternalStoreRules.validEpoch(s.lastCheckedEpochSeconds))
        require(high == null || ExternalStoreRules.validOrigin(high))
        require(s.networks.size <= ExternalStoreRules.MAX_NETWORKS)
        s.networks.forEach { (network, history) ->
            require(ExternalStoreRules.validKey(network))
            require(high != null && ExternalStoreRules.validWorking(history.current))
            require(versionAtMost(history.current.origin, high))
            val prev = history.previous
            if (prev != null) {
                require(ExternalStoreRules.validWorking(prev))
                require(versionAtMost(prev.origin, history.current.origin))
                require(!ExternalStoreRules.sameIdentity(history.current, prev))
            }
        }
    }
    private fun versionAtMost(left: ExternalStrategyOrigin, right: ExternalStrategyOrigin) =
        left.version < right.version || left == right

    private fun writeOrigin(out: DataOutputStream, origin: ExternalStrategyOrigin) {
        out.writeUTF(origin.tag)
        out.writeUTF(origin.commitSha)
        out.writeUTF(origin.blobSha)
    }
    private fun readOrigin(input: DataInputStream): ExternalStrategyOrigin {
        val tag = input.readUTF()
        val version = YoutubeExternalStrategySource.parseVersion(tag) ?: error("Invalid release origin")
        return ExternalStrategyOrigin(tag, version, input.readUTF(), input.readUTF()).also {
            require(ExternalStoreRules.validOrigin(it))
        }
    }
    private fun writeWorking(out: DataOutputStream, candidate: ExternalWorkingCandidate) {
        writeOrigin(out, candidate.origin)
        out.writeInt(candidate.row)
        out.writeByte(candidate.tlsSplitBytes)
        out.writeLong(candidate.verifiedEpochSeconds)
    }
    private fun readWorking(input: DataInputStream) = ExternalWorkingCandidate(
        readOrigin(input), input.readInt(), input.readUnsignedByte(), input.readLong()
    ).also { require(ExternalStoreRules.validWorking(it)) }
}
