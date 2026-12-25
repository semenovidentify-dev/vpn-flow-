package org.olcbox.app.vpn

import java.util.Base64
import java.io.File

private class FixtureTransport(
    private val raw: ByteArray,
    private val tag: String = "v.1.8.3",
    private val draft: Boolean = false,
    private val prerelease: Boolean = false,
    private val corrupt: Boolean = false,
    private val changedCommit: Boolean = false
) : ExternalGitHubTransport {
    private val sha = (if (changedCommit) "c" else "b").repeat(40)
    override fun latestStableRelease() = ExternalStableRelease(tag, draft, prerelease)
    override fun resolveTag(tag: String) = ExternalGitRef("refs/tags/$tag", ExternalGitObject("tag", "a".repeat(40)))
    override fun annotatedTag(sha: String) = ExternalGitObject("commit", this.sha)
    override fun readStrategyBlob(commitSha: String): ExternalGitContent {
        check(commitSha == sha)
        return ExternalGitContent(YoutubeExternalStrategySource.PATH, "file", "base64",
            raw.size, if (corrupt) "f".repeat(40) else YoutubeExternalStrategySource.blobHash(raw),
            Base64.getEncoder().encodeToString(raw))
    }
}
fun externalStrategyTest(args: Array<String> = emptyArray()) {
    val source = "-s1\n-s1\n-s2\n-d1 -a1\n-s4+s -r9+s -a1\n-s1;id\n-s1 -n host\n-s1 -a1\n".toByteArray()
    val fromFixture = YoutubeExternalStrategySource.fetch(FixtureTransport(source), null) ?: error("No import")
    check(fromFixture.totalRows == 8 && fromFixture.rejectedRows == 6 && fromFixture.duplicates == 1)
    check(fromFixture.candidates.single().tlsSplitBytes == 1)
    check(fromFixture.futureSplitRecordRows == 4 + 1) // duplicate split1, split2, split+record, split+UDP fake
    check(fromFixture.futureSplitRecordDisorderRows == 6)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source, corrupt = true), null) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source, prerelease = true), null) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source, draft = true), null) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source, tag = "v.1.8.2"), fromFixture.origin) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source, changedCommit = true), fromFixture.origin) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport("-d1".toByteArray()), fromFixture.origin) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(source), fromFixture.origin) != null)
    check(YoutubeExternalStrategySource.parseVersion("v.1.8.3-beta") == null)
    check(YoutubeExternalStrategySource.parseVersion("../../etc/passwd") == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport(ByteArray(16_385)), null) == null)
    check(YoutubeExternalStrategySource.fetch(FixtureTransport("-s1\n".repeat(129).toByteArray()), null) == null)

    val calls = mutableListOf<String>()
    val rest = YoutubeExternalGitHubRest(ExternalBoundedJsonReader { url, maxBytes ->
        calls.add(url)
        check(maxBytes in 8_192..131_072)
        when (url) {
            YoutubeExternalStrategySource.releaseUrl() -> mapOf("tag_name" to "v.1.8.3", "draft" to false, "prerelease" to false)
            YoutubeExternalStrategySource.tagUrl("v.1.8.3") -> mapOf("ref" to "refs/tags/v.1.8.3",
                "object" to mapOf("type" to "tag", "sha" to "a".repeat(40)))
            YoutubeExternalStrategySource.annotatedTagUrl("a".repeat(40)) ->
                mapOf("object" to mapOf("type" to "commit", "sha" to "b".repeat(40)))
            YoutubeExternalStrategySource.contentUrl("b".repeat(40)) ->
                mapOf("path" to YoutubeExternalStrategySource.PATH, "type" to "file", "encoding" to "base64",
                    "size" to source.size, "sha" to YoutubeExternalStrategySource.blobHash(source),
                    "content" to Base64.getEncoder().encodeToString(source),
                    "download_url" to "https://untrusted.invalid")
            else -> error("Unexpected URL")
        }
    })
    check(YoutubeExternalStrategySource.fetch(rest, null)?.candidates?.size == 1)
    check(calls.size == 4 && calls.all { it.startsWith(YoutubeExternalStrategySource.REPO_API) })

    val one = YoutubeExternalProbePlan(fromFixture.candidates, 1, 0)
    val token = one.next(1, 0) ?: error("No token")
    check(one.next(1, 1) == null)
    check(!one.complete(ExternalProbeToken(1, token.candidate, 1, 6000), 1, 500,
        ExternalProbeResult.VerifiedBoundPlayback, 500))
    check(one.complete(token, 1, 500, ExternalProbeResult.VerifiedBoundPlayback, 500))
    check(one.winner(1)?.elapsedMs == 500L && one.winner(2) == null)
    one.revoke()
    check(one.winner(1) == null)

    val two = YoutubeExternalProbePlan(fromFixture.candidates, 1, 0)
    val t2 = two.next(1, 0) ?: error("No token")
    check(!two.complete(t2, 2, 500, ExternalProbeResult.VerifiedBoundPlayback, 500))
    check(two.winner(1) == null)
    val three = YoutubeExternalProbePlan(fromFixture.candidates, 1, 0)
    val t3 = three.next(1, 0) ?: error("No token")
    check(!three.complete(t3, 1, 500, ExternalProbeResult.Indeterminate, 500))
    check(three.winner(1) == null)
    val four = YoutubeExternalProbePlan(fromFixture.candidates, 1, 0)
    val t4 = four.next(1, 0) ?: error("No token")
    check(!four.complete(t4, 1, 6_001, ExternalProbeResult.VerifiedBoundPlayback, 500))
    check(four.winner(1) == null)

    // Optional actual upstream bytes from temporary read-only fixture; never distribute its source here.
    if (args.isNotEmpty()) {
        val raw = File(args[0]).readBytes()
        check(YoutubeExternalStrategySource.blobHash(raw) == "5863122486bcf938c51dfb15e52afd13386076b9")
        val actual = YoutubeExternalStrategySource.fetch(FixtureTransport(raw), null) ?: error("No actual import")
        check(actual.totalRows == 60 && actual.rejectedRows == 60 && actual.candidates.isEmpty())
        check(actual.futureSplitRecordRows == 1 && actual.futureSplitRecordDisorderRows == 9)
        println("PASS: actual v.1.8.3 blob; 60 rejected by staged native gate, audit-only profiles 1/9")
    }
    println("PASS: unsigned source integrity, release replay/retagging, complete rows, manual bounded probe fencing")
}
