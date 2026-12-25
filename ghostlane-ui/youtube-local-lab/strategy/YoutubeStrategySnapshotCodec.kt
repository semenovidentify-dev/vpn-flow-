package org.olcbox.app.vpn

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream

/** Bounded local record. Signature verification remains mandatory after decoding. */
internal object YoutubeStrategySnapshotCodec {
    const val MAX_RECORD_BYTES = 16_384
    private const val MAGIC = 0x4f425331 // OBS1

    fun encode(snapshot: StrategySnapshot): ByteArray {
        require(snapshot.preferences.size <= 32)
        val buffer = ByteArrayOutputStream()
        DataOutputStream(buffer).use { out ->
            out.writeInt(MAGIC)
            out.writeLong(snapshot.highWater)
            out.writeLong(snapshot.lastUpdated ?: -1L)
            out.writeBoolean(snapshot.rolledBack)
            fun writePack(pack: SignedYoutubePack?) {
                out.writeBoolean(pack != null)
                if (pack != null) {
                    val bytes = pack.payload()
                    out.writeInt(bytes.size)
                    out.write(bytes)
                    out.write(pack.signature())
                }
            }
            writePack(snapshot.current)
            writePack(snapshot.lastGood)
            out.writeInt(snapshot.preferences.size)
            snapshot.preferences.forEach { (network, pref) ->
                require(network.length == 64 && pref.packDigest.length <= 64 && pref.strategyId.length <= 32)
                out.writeUTF(network)
                out.writeUTF(pref.packDigest)
                out.writeUTF(pref.strategyId)
            }
        }
        return buffer.toByteArray().also { require(it.size <= MAX_RECORD_BYTES) }
    }

    fun decode(encoded: ByteArray): StrategySnapshot? = try {
        require(encoded.size in 1..MAX_RECORD_BYTES)
        DataInputStream(ByteArrayInputStream(encoded)).use { input ->
            require(input.readInt() == MAGIC)
            val highWater = input.readLong()
            val updated = input.readLong()
            require(updated == -1L || updated > 0L)
            fun strictBoolean(): Boolean = input.readUnsignedByte().also { require(it in 0..1) } == 1
            val rolledBack = strictBoolean()
            fun readPack(): SignedYoutubePack? {
                if (!strictBoolean()) return null
                val size = input.readInt()
                require(size in 1..VerifiedYoutubePack.MAX_BYTES)
                val bytes = ByteArray(size).also { input.readFully(it) }
                val signature = ByteArray(64).also { input.readFully(it) }
                return SignedYoutubePack(bytes, signature)
            }
            val current = readPack()
            val good = readPack()
            val size = input.readInt()
            require(size in 0..32)
            val prefs = LinkedHashMap<String, StrategyPreference>()
            repeat(size) {
                val key = input.readUTF()
                val digest = input.readUTF()
                val strategy = input.readUTF()
                require(key.length == 64 && digest.length <= 64 && strategy.length <= 32 && key !in prefs)
                prefs[key] = StrategyPreference(digest, strategy)
            }
            require(input.available() == 0)
            StrategySnapshot(current, good, highWater, updated.takeIf { it > 0L }, rolledBack, prefs)
        }
    } catch (_: Exception) { null }
}
