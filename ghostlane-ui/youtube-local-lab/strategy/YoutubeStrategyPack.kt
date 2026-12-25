package org.olcbox.app.vpn

import java.nio.charset.StandardCharsets
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Signature
import java.security.spec.X509EncodedKeySpec

/**
 * Declarative contract only. No shell, executable downloads, argument strings, network
 * destinations or mutable native-global values. Fixed TLS-only mode; unknown fields fail.
 */
internal class YoutubeStrategy internal constructor(val id: String, val tlsSplitBytes: Int) {
    init { require(tlsSplitBytes in setOf(1, 2, 4, 8, 16, 32)) }
}

internal class SignedYoutubePack(payload: ByteArray, signature: ByteArray) {
    init { require(payload.size in 1..4096 && signature.size == 64) }
    private val payloadBytes = payload.copyOf()
    private val signatureBytes = signature.copyOf()
    fun payload() = payloadBytes.copyOf()
    fun signature() = signatureBytes.copyOf()
}

internal class VerifiedYoutubePack private constructor(
    val version: Long,
    val issuedEpochSeconds: Long,
    strategies: List<YoutubeStrategy>,
    val digest: String,
    val signed: SignedYoutubePack?
) {
    private val definitions = strategies.toList()
    fun definitions(): List<YoutubeStrategy> = definitions.toList()
    fun find(id: String): YoutubeStrategy? = definitions.firstOrNull { it.id == id }
    fun first(): YoutubeStrategy = definitions.first()

    companion object {
        const val MAX_BYTES = 4096
        const val ENGINE = "byedpi-0.17.3-wifi-lab-1"
        const val MAGIC = "obhodus-youtube-strategies-v1"
        private val DOMAIN = "Obhodus strategy pack signature v1\u0000".toByteArray(StandardCharsets.US_ASCII)
        private val strategyId = Regex("[a-z0-9][a-z0-9-]{0,31}")
        private val unsignedInteger = Regex("[1-9][0-9]{0,11}")
        private val allowedOffsets = setOf(1, 2, 4, 8, 16, 32)
        private const val MAX_VERSION = 999_999_999_999L
        private const val MAX_EPOCH = 253_402_300_799L
        fun builtIn() = VerifiedYoutubePack(0L, 0L,
            listOf(YoutubeStrategy("split1", 1)), "builtin-$ENGINE", null)

        /** Public key must come from the APK trust store, not from the downloaded envelope. */
        fun verify(envelope: SignedYoutubePack, pinnedKeyX509: ByteArray): VerifiedYoutubePack? = try {
            val payload = envelope.payload()
            val sig = envelope.signature()
            require(payload.size in 1..MAX_BYTES && sig.size == 64 && pinnedKeyX509.size in 44..128)
            val key = KeyFactory.getInstance("Ed25519").generatePublic(X509EncodedKeySpec(pinnedKeyX509))
            val verifier = Signature.getInstance("Ed25519")
            verifier.initVerify(key)
            verifier.update(DOMAIN)
            verifier.update(payload)
            require(verifier.verify(sig))
            parse(payload, envelope)
        } catch (_: Exception) {
            null
        }

        private fun parse(payload: ByteArray, envelope: SignedYoutubePack): VerifiedYoutubePack {
            require(payload.all { it.toInt() == 10 || it.toInt() in 32..126 })
            val source = String(payload, StandardCharsets.US_ASCII)
            require(source.endsWith("\n"))
            val lines = source.dropLast(1).split('\n')
            require(lines.size in 5..12 && lines[0] == MAGIC)
            fun number(line: String, prefix: String, bound: Long): Long {
                require(line.startsWith(prefix))
                val raw = line.removePrefix(prefix)
                require(unsignedInteger.matches(raw))
                return raw.toLong().also { require(it in 1..bound) }
            }
            val version = number(lines[1], "version=", MAX_VERSION)
            require(lines[2] == "engine=$ENGINE")
            val issued = number(lines[3], "issued=", MAX_EPOCH)
            val definitions = lines.drop(4).map { line ->
                require(line.startsWith("strategy="))
                val values = line.removePrefix("strategy=").split('|')
                require(values.size == 2 && strategyId.matches(values[0]))
                require(unsignedInteger.matches(values[1]))
                val split = values[1].toInt()
                require(split in allowedOffsets)
                YoutubeStrategy(values[0], split)
            }
            require(definitions.map { it.id }.toSet().size == definitions.size)
            val digest = MessageDigest.getInstance("SHA-256").digest(payload).joinToString("") {
                "%02x".format(it.toInt() and 0xff)
            }
            return VerifiedYoutubePack(version, issued, definitions, digest, envelope)
        }
    }
}
