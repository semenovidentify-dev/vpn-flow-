package org.olcbox.app.vpn

import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.util.Base64

/**
 * Third-party source is deliberately separate from signed-pack trust. The Git object hash
 * checks consistency of bytes with the API response, not an independent digital signature.
 * Implement the fixed REST transport using bounded HTTPS/JSON reads, no redirects and no polling.
 */
internal data class ExternalStableRelease(val tag: String, val draft: Boolean, val prerelease: Boolean)
internal data class ExternalGitObject(val type: String, val sha: String)
internal data class ExternalGitRef(val ref: String, val objectRef: ExternalGitObject)
internal data class ExternalGitContent(val path: String, val type: String, val encoding: String,
                                      val size: Int, val sha: String, val base64: String)
internal interface ExternalGitHubTransport {
    fun latestStableRelease(): ExternalStableRelease
    fun resolveTag(tag: String): ExternalGitRef
    fun annotatedTag(sha: String): ExternalGitObject
    fun readStrategyBlob(commitSha: String): ExternalGitContent
}
internal data class ExternalReleaseVersion(val major: Int, val minor: Int, val patch: Int) :
    Comparable<ExternalReleaseVersion> {
    override fun compareTo(other: ExternalReleaseVersion): Int =
        compareValuesBy(this, other, { it.major }, { it.minor }, { it.patch })
}
internal data class ExternalStrategyOrigin(val tag: String, val version: ExternalReleaseVersion,
                                           val commitSha: String, val blobSha: String)
internal class ExternalStrategyCandidate internal constructor(
    val origin: ExternalStrategyOrigin, val row: Int, val tlsSplitBytes: Int
)
internal data class ExternalStrategyImport(
    val origin: ExternalStrategyOrigin,
    val totalRows: Int,
    val rejectedRows: Int,
    val duplicates: Int,
    val futureSplitRecordRows: Int,
    val futureSplitRecordDisorderRows: Int,
    val candidates: List<ExternalStrategyCandidate>
)
internal object YoutubeExternalStrategySource {
    const val REPO_API = "https://api.github.com/repos/romanvht/ByeByeDPI"
    const val PATH = "app/src/main/assets/proxytest_strategies.list"
    const val MAX_BLOB_BYTES = 16_384
    const val MAX_ROWS = 128
    private val shaPattern = Regex("[0-9a-f]{40}")
    private val releasePattern = Regex("v\\.?(0|[1-9][0-9]{0,3})\\.(0|[1-9][0-9]{0,3})\\.(0|[1-9][0-9]{0,3})")
    private val safeSingleSplit = Regex("-s(1|2|4|8|16|32)")
    // Exact staged native capabilities. No caller/remote-supplied capability list.
    private val nativeOffsets = setOf(1)
    internal enum class AuditProfile { SplitRecord, SplitRecordDisorder }
    internal enum class AuditOp { Split, TlsRecord, Disorder }
    internal enum class AuditAnchor { Absolute, SniStart, SniMiddle, SniEnd }
    internal data class AuditStep(val op: AuditOp, val bytes: Int, val anchor: AuditAnchor)
    internal data class AuditProgram(val steps: List<AuditStep>, val udpFakeCount: Int)
    private val auditToken = Regex("-([srd])([1-9]|[1-5][0-9]|6[0-4])(?:\\+s([mse])?)?")
    /**
     * Audit only. No path from these typed future programs to active candidates or JNI.
     * Full-token matches; cap 11 operations, 1..64 byte offsets, exactly one optional
     * UDP fake count of 1. Stage1 still denies UDP. Enabling future modes requires separate
     * socket behavior/security audit and new pinned engine capability identifier.
     */
    fun auditFutureRow(row: String, profile: AuditProfile): AuditProgram? {
        val tokens = row.split(' ')
        if (row.length > 512 || tokens.size !in 1..12) return null
        val steps = ArrayList<AuditStep>()
        var udpFake = 0
        for (token in tokens) {
            if (token == "-a1") {
                if (udpFake != 0) return null
                udpFake = 1
                continue
            }
            val fields = auditToken.matchEntire(token)?.groupValues ?: return null
            val op = when (fields[1]) {
                "s" -> AuditOp.Split
                "r" -> AuditOp.TlsRecord
                "d" -> if (profile == AuditProfile.SplitRecordDisorder) AuditOp.Disorder else return null
                else -> return null
            }
            val anchor = if ('+' !in token) AuditAnchor.Absolute else when (fields[3]) {
                "", "s" -> AuditAnchor.SniStart
                "m" -> AuditAnchor.SniMiddle
                "e" -> AuditAnchor.SniEnd
                else -> return null
            }
            steps.add(AuditStep(op, fields[2].toInt(), anchor))
            if (steps.size > 11) return null
        }
        if (steps.isEmpty()) return null
        return AuditProgram(steps.toList(), udpFake)
    }

    fun releaseUrl() = "$REPO_API/releases/latest"
    fun tagUrl(tag: String): String { require(parseVersion(tag) != null); return "$REPO_API/git/ref/tags/$tag" }
    fun annotatedTagUrl(sha: String): String { require(shaPattern.matches(sha)); return "$REPO_API/git/tags/$sha" }
    fun contentUrl(commitSha: String): String {
        require(shaPattern.matches(commitSha)); return "$REPO_API/contents/$PATH?ref=$commitSha"
    }
    fun parseVersion(tag: String): ExternalReleaseVersion? {
        val fields = releasePattern.matchEntire(tag)?.groupValues ?: return null
        return ExternalReleaseVersion(fields[1].toInt(), fields[2].toInt(), fields[3].toInt())
    }
    /** Explicit UI action only. Caller enforces bounded response reading/timeout/cancellation. */
    fun fetch(transport: ExternalGitHubTransport, previous: ExternalStrategyOrigin?): ExternalStrategyImport? = try {
        val release = transport.latestStableRelease()
        require(!release.draft && !release.prerelease)
        val version = parseVersion(release.tag) ?: error("Invalid release tag")
        if (previous != null) require(version >= previous.version)
        val resolved = transport.resolveTag(release.tag)
        require(resolved.ref == "refs/tags/${release.tag}" && shaPattern.matches(resolved.objectRef.sha))
        val commit = when (resolved.objectRef.type) {
            "commit" -> resolved.objectRef
            "tag" -> transport.annotatedTag(resolved.objectRef.sha)
            else -> error("Invalid tag target")
        }
        require(commit.type == "commit" && shaPattern.matches(commit.sha))
        val file = transport.readStrategyBlob(commit.sha)
        require(file.path == PATH && file.type == "file" && file.encoding == "base64")
        require(file.size in 1..MAX_BLOB_BYTES && shaPattern.matches(file.sha))
        require(file.base64.length <= MAX_BLOB_BYTES * 2)
        // GitHub wraps base64 strings with LF. Reject all other non-base64 input.
        require(file.base64.all { it in 'A'..'Z' || it in 'a'..'z' || it in '0'..'9' || it in "+/=\n" })
        val raw = Base64.getDecoder().decode(file.base64.replace("\n", ""))
        require(raw.size == file.size && blobHash(raw) == file.sha)
        val origin = ExternalStrategyOrigin(release.tag, version, commit.sha, file.sha)
        // Detect retagging/changed content for a release already seen.
        if (previous != null && version == previous.version) require(origin == previous)
        parse(origin, raw)
    } catch (_: Exception) { null }

    fun blobHash(raw: ByteArray): String {
        val hash = MessageDigest.getInstance("SHA-1") // Git's SHA-1 object identity, NOT a signature.
        hash.update("blob ${raw.size}\u0000".toByteArray(StandardCharsets.US_ASCII))
        hash.update(raw)
        return hash.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    private fun parse(origin: ExternalStrategyOrigin, raw: ByteArray): ExternalStrategyImport {
        require(raw.all { it.toInt() == 10 || it.toInt() == 13 || it.toInt() in 32..126 })
        val text = String(raw, StandardCharsets.US_ASCII).replace("\r\n", "\n")
        require('\r' !in text)
        val rows = text.removeSuffix("\n").split('\n')
        require(rows.size in 1..MAX_ROWS && rows.all { it.length <= 512 })
        val candidates = ArrayList<ExternalStrategyCandidate>()
        val seen = HashSet<Int>()
        var rejected = 0
        var duplicates = 0
        rows.forEachIndexed { index, row ->
            // Complete line match, not partial extraction, no quoting, flags, -a1 UDP
            // fake count, shell, destination, placeholder or multi-token strings.
            val offset = safeSingleSplit.matchEntire(row)?.groupValues?.get(1)?.toInt()
            when {
                offset == null || offset !in nativeOffsets -> rejected++
                !seen.add(offset) -> duplicates++
                else -> candidates.add(ExternalStrategyCandidate(origin, index + 1, offset))
            }
        }
        return ExternalStrategyImport(origin, rows.size, rejected, duplicates,
            rows.count { auditFutureRow(it, AuditProfile.SplitRecord) != null },
            rows.count { auditFutureRow(it, AuditProfile.SplitRecordDisorder) != null },
            candidates.toList())
    }
}
