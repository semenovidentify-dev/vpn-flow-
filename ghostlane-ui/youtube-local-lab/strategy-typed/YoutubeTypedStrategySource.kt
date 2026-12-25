package org.olcbox.app.vpn

import java.nio.charset.StandardCharsets
import java.util.Base64

/**
 * Separate active capability gate for stage3. Reuses fixed GitHub REST transport and strict
 * provenance model; raw third-party data is ephemeral and NEVER sent to JNI or persisted.
 */
internal object YoutubeTypedStrategySource {
    private val sha = Regex("[0-9a-f]{40}")
    private val step = Regex("-([srd])([1-9]|[1-5][0-9]|6[0-4])(?:\\+s([me])?)?")

    /** Every token must be recognized. Exact grammar, no shell/quotes/free text/repeat/group/TTL. */
    fun parseProgram(row: String): TypedDpiProgram? {
        if (row.length !in 1..512) return null
        val tokens = row.split(' ')
        if (tokens.size !in 1..12) return null
        val steps = ArrayList<TypedDpiStep>()
        var udpFake = 0
        var sawUdp = false
        for (token in tokens) {
            if (token == "-a0" || token == "-a1") {
                if (sawUdp) return null
                sawUdp = true
                udpFake = token.last() - '0'
                continue
            }
            val fields = step.matchEntire(token)?.groupValues ?: return null
            val op = when (fields[1]) {
                "s" -> TypedDpiOp.Split
                "r" -> TypedDpiOp.TlsRecord
                "d" -> TypedDpiOp.Disorder
                else -> return null
            }
            val anchor = if ('+' !in token) TypedDpiAnchor.Absolute else when (fields[3]) {
                "" -> TypedDpiAnchor.SniStart
                "m" -> TypedDpiAnchor.SniMiddle
                "e" -> TypedDpiAnchor.SniEnd
                else -> return null
            }
            steps.add(TypedDpiStep(op, fields[2].toInt(), anchor))
            if (steps.size > 11) return null
        }
        if (steps.isEmpty()) return null
        return TypedDpiProgram(steps, udpFake)
    }

    /** Explicit manual click only; transport enforces HTTP, redirects, framing and bounded I/O. */
    fun fetch(transport: ExternalGitHubTransport, previous: ExternalStrategyOrigin?): TypedDpiImport? = try {
        val release = transport.latestStableRelease()
        require(!release.draft && !release.prerelease)
        val version = YoutubeExternalStrategySource.parseVersion(release.tag) ?: error("Invalid release")
        if (previous != null) require(version >= previous.version)
        val ref = transport.resolveTag(release.tag)
        require(ref.ref == "refs/tags/${release.tag}" && sha.matches(ref.objectRef.sha))
        val commit = when (ref.objectRef.type) {
            "commit" -> ref.objectRef
            "tag" -> transport.annotatedTag(ref.objectRef.sha)
            else -> error("Invalid tag target")
        }
        require(commit.type == "commit" && sha.matches(commit.sha))
        val file = transport.readStrategyBlob(commit.sha)
        require(file.path == YoutubeExternalStrategySource.PATH && file.type == "file" && file.encoding == "base64")
        require(file.size in 1..YoutubeExternalStrategySource.MAX_BLOB_BYTES && sha.matches(file.sha))
        require(file.base64.length <= YoutubeExternalStrategySource.MAX_BLOB_BYTES * 2)
        require(file.base64.all { it in 'A'..'Z' || it in 'a'..'z' || it in '0'..'9' || it in "+/=\n" })
        val raw = Base64.getDecoder().decode(file.base64.replace("\n", ""))
        require(raw.size == file.size && YoutubeExternalStrategySource.blobHash(raw) == file.sha)
        val origin = ExternalStrategyOrigin(release.tag, version, commit.sha, file.sha)
        if (previous != null && version == previous.version) require(origin == previous)
        parse(origin, raw)
    } catch (_: Exception) { null }

    private fun parse(origin: ExternalStrategyOrigin, raw: ByteArray): TypedDpiImport {
        require(raw.all { it.toInt() == 10 || it.toInt() == 13 || it.toInt() in 32..126 })
        val source = String(raw, StandardCharsets.US_ASCII).replace("\r\n", "\n")
        require('\r' !in source)
        val rows = source.removeSuffix("\n").split('\n')
        require(rows.size in 1..YoutubeExternalStrategySource.MAX_ROWS &&
            rows.all { it.length <= 512 })
        val seen = HashSet<TypedDpiProgram>()
        val accepted = ArrayList<TypedDpiCandidate>()
        var rejected = 0
        var duplicates = 0
        rows.forEachIndexed { index, row ->
            val typed = parseProgram(row)
            when {
                typed == null -> rejected++
                !seen.add(typed) -> duplicates++
                else -> accepted.add(TypedDpiCandidate(origin, index + 1, typed))
            }
        }
        return TypedDpiImport(origin, rows.size, rejected, duplicates, accepted.toList())
    }
}
