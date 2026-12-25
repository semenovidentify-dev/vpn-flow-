package org.olcbox.app.vpn

import java.io.File
import java.util.Base64

private class TypedFixtureTransport(private val raw: ByteArray,
                                    private val tag: String = "v.1.8.3",
                                    private val corrupt: Boolean = false) : ExternalGitHubTransport {
    override fun latestStableRelease() = ExternalStableRelease(tag, false, false)
    override fun resolveTag(tag: String) = ExternalGitRef("refs/tags/$tag", ExternalGitObject("tag", "a".repeat(40)))
    override fun annotatedTag(sha: String) = ExternalGitObject("commit", "b".repeat(40))
    override fun readStrategyBlob(commitSha: String): ExternalGitContent {
        check(commitSha == "b".repeat(40))
        return ExternalGitContent(YoutubeExternalStrategySource.PATH, "file", "base64",
            raw.size, if (corrupt) "f".repeat(40) else YoutubeExternalStrategySource.blobHash(raw),
            Base64.getEncoder().encodeToString(raw))
    }
}
fun programAndImportTest(args: Array<String>) {
    val parsed = YoutubeTypedStrategySource.parseProgram("-s1 -r64+sm -d3+se -s4+s -a1") ?: error("No program")
    check(parsed.udpFake == 1)
    check(parsed.nativeTriples().contentEquals(intArrayOf(0,1,0,1,64,2,2,3,3,0,4,1)))
    val array = parsed.nativeTriples()
    array.fill(-1)
    check(parsed.nativeTriples().contentEquals(intArrayOf(0,1,0,1,64,2,2,3,3,0,4,1)))
    check(TypedDpiProgram.fromNative(parsed.nativeTriples(), parsed.udpFake) == parsed)
    check(YoutubeTypedStrategySource.parseProgram("-s1 -a0") == TypedDpiProgram.builtIn())
    for (row in listOf(
        "-s0", "-d65", "-s-1", "-r01", "-s1+ss", "-s1+sr", "-s1+h",
        "-d3:5:3+s", "-s1 -a2", "-s1 -a1 -a0", "-a1", "-s1 -n host",
        "-s1 -Qx", "-s1 -At,r,s,c", "-s1 -f1", "-s1 -o1", "-s1 -t6",
        "-s1 -q1", "-s1 -Mhr", "-s1 -I0.0.0.0", "-s1 -H/etc/passwd",
        "-s1;id", " -s1", "-s1 ", "-s1  -a1", "-s1\t-a1", List(12) { "-s1" }.joinToString(" ")
    )) check(YoutubeTypedStrategySource.parseProgram(row) == null) { "Accepted unsupported row" }
    for (triples in listOf(intArrayOf(), intArrayOf(3,1,0), intArrayOf(0,0,0), intArrayOf(0,65,0),
        intArrayOf(0,1,4), intArrayOf(0,1), IntArray(36) { 1 }))
        check(TypedDpiProgram.fromNative(triples, 1) == null)
    check(TypedDpiProgram.fromNative(intArrayOf(0,1,0), 2) == null)
    val fixture = "-s1\n-s1 -a0\n-s1 -a1\n-r5+s -d4+sm -a1\n-s1 -f1\n".toByteArray()
    val update = YoutubeTypedStrategySource.fetch(TypedFixtureTransport(fixture), null) ?: error("No update")
    check(update.totalRows == 5 && update.rejectedRows == 1 && update.duplicates == 1 && update.candidates.size == 3)
    check(YoutubeTypedStrategySource.fetch(TypedFixtureTransport(fixture, corrupt = true), null) == null)
    check(YoutubeTypedStrategySource.fetch(TypedFixtureTransport(fixture, tag = "v.1.8.2"), update.origin) == null)
    check(YoutubeTypedStrategySource.fetch(TypedFixtureTransport(fixture + "-d1\n".toByteArray()), update.origin) == null)

    // Bounded monotonic manual sequential plan, old-generation and overflow guards.
    val p = YoutubeTypedProbePlan(update.candidates, 1, 0)
    val first = p.next(1, 0) ?: error("No probe")
    check(p.next(1, 1) == null)
    check(p.complete(first, 1, 500, TypedDpiProbeResult.ConfirmedLocalFailure, 500))
    val second = p.next(1, 500) ?: error("No probe")
    check(!p.complete(second, 2, 700, TypedDpiProbeResult.VerifiedBoundPlayback, 200))
    check(p.winner(1) == null)
    val timeout = YoutubeTypedProbePlan(update.candidates, 1, 0)
    val timed = timeout.next(1,0)!!
    check(!timeout.complete(timed, 1, 6001, TypedDpiProbeResult.VerifiedBoundPlayback, 100))
    check(timeout.winner(1) == null)
    if (args.isNotEmpty()) {
        val raw = File(args[0]).readBytes()
        check(YoutubeExternalStrategySource.blobHash(raw) == "5863122486bcf938c51dfb15e52afd13386076b9")
        val actual = YoutubeTypedStrategySource.fetch(TypedFixtureTransport(raw), null) ?: error("No actual import")
        check(actual.totalRows == 60 && actual.rejectedRows == 51 && actual.duplicates == 0)
        check(actual.candidates.map { it.row } == listOf(11,12,14,25,30,35,48,58,60))
        check(actual.candidates.all { it.program.udpFake == 1 &&
            TypedDpiProgram.fromNative(it.program.nativeTriples(), it.program.udpFake) == it.program })
        // All nine fail in this synthetic plan; no hidden retry after exact cap.
        val all = YoutubeTypedProbePlan(actual.candidates, 1, 0)
        var elapsed = 0L
        repeat(9) {
            val token = all.next(1, elapsed) ?: error("Missing candidate")
            elapsed += 1000
            check(all.complete(token, 1, elapsed, TypedDpiProbeResult.ConfirmedLocalFailure, 1000))
        }
        check(all.next(1, elapsed) == null && all.winner(1) == null)
        println("PASS: exact v.1.8.3 blob, 9/60 full typed candidates in rows 11,12,14,25,30,35,48,58,60; 51 rejected")
    }
    println("PASS: native typed schema, full-row allowlist/ABI bounds, unsigned provenance, bounded probe")
}
