package org.olcbox.app.vpn

import java.nio.file.Files
import java.nio.file.StandardOpenOption

private class TestStoreBackend(var bytes: ByteArray? = null) : ExternalStoreBackend {
    var failWrite = false
    var uncertain = false
    var writes = 0
    override fun read() = bytes?.copyOf()
    override fun write(bytes: ByteArray) {
        if (failWrite) error("Disk full before replacement")
        if (uncertain) throw ExternalCommitUncertain(IllegalStateException("Directory sync failed"))
        this.bytes = bytes.copyOf()
        writes++
    }
}

private fun fixtureProgram() = TypedDpiProgram(
    listOf(TypedDpiStep(TypedDpiOp.Split, 4, TypedDpiAnchor.SniStart),
           TypedDpiStep(TypedDpiOp.TlsRecord, 9, TypedDpiAnchor.SniEnd)), 1
)
private fun fixtureImport(version: Int, row: Int = 1, changedTag: Boolean = false): TypedDpiImport {
    val tag = "v.1.8.$version"
    val origin = ExternalStrategyOrigin(tag, ExternalReleaseVersion(1, 8, version),
        (if (changedTag) "c" else "a").repeat(40), "b".repeat(40))
    return TypedDpiImport(origin, 1, 0, 0, listOf(TypedDpiCandidate(origin, row, fixtureProgram())))
}
private fun proven(store: YoutubeTypedStore, token: TypedWifiStoreToken,
                   update: TypedDpiImport): YoutubeTypedProbePlan {
    val p = store.startProbe(token, token.generation, update, 0L) ?: error("No plan")
    val attempt = p.next(token.generation, 0L) ?: error("No candidate")
    check(p.complete(attempt, token.generation, 200L, TypedDpiProbeResult.VerifiedBoundPlayback, 200L))
    return p
}
fun main(args: Array<String>) {
    programAndImportTest(args)
    val backend = TestStoreBackend()
    val store = YoutubeTypedStore.open(backend)
    val netA = "1".repeat(64)
    val netB = "2".repeat(64)
    val first = fixtureImport(3)
    val second = fixtureImport(4)
    check(!store.isBlocked())
    check(store.observe(first, 1L) == ExternalStoreResult.Saved)
    val firstToken = store.begin(1L, netA)
    val firstPlan = proven(store, firstToken, first)
    check(store.promote(firstToken, 1, firstPlan, 2L) == ExternalStoreResult.Saved)
    val prior = store.lastWorking(store.begin(2, netA), 2) ?: error("No first LKG")
    check(prior.origin == first.origin)
    check(store.lastWorking(store.begin(3, netB), 3) == null)
    val initialWrites = backend.writes
    check(store.observe(first, 1L) == ExternalStoreResult.NoChange)
    check(backend.writes == initialWrites)
    check(store.observe(fixtureImport(3, changedTag = true), 3L) == ExternalStoreResult.Rejected)
    check(store.observe(fixtureImport(2), 3L) == ExternalStoreResult.Rejected)
    check(store.lastWorking(store.begin(4, netA), 4) == prior)

    // Failed observed update must not overwrite previous high-water or LKG.
    backend.failWrite = true
    check(store.observe(second, 4L) == ExternalStoreResult.WriteFailed)
    check(store.snapshot().highWater == first.origin)
    check(store.lastWorking(store.begin(5, netA), 5) == prior)
    backend.failWrite = false
    check(store.observe(second, 4L) == ExternalStoreResult.Saved)
    check(store.lastWorking(store.begin(6, netA), 6) == prior)
    
    // Wi-Fi loss during probe and reuse of stale tokens/plans cannot promote.
    val stale = store.begin(7, netA)
    val stalePlan = proven(store, stale, second)
    check(store.promote(stale, 8, stalePlan, 5L) == ExternalStoreResult.Rejected)
    store.revoke()
    val newToken = store.begin(8, netA)
    check(store.promote(newToken, 8, stalePlan, 5L) == ExternalStoreResult.Rejected)
    val currentPlan = proven(store, newToken, second)
    backend.failWrite = true
    check(store.promote(newToken, 8, currentPlan, 5L) == ExternalStoreResult.WriteFailed)
    check(store.lastWorking(store.begin(9, netA), 9) == prior)
    check(YoutubeTypedStore.open(backend).snapshot().networks[netA]?.current == prior)
    backend.failWrite = false

    val t = store.begin(10, netA)
    val p = proven(store, t, second)
    check(store.promote(t, 10, p, 6L) == ExternalStoreResult.Saved)
    val restored = YoutubeTypedStore.open(backend)
    check(restored.snapshot().highWater == second.origin)
    val hist = restored.snapshot().networks[netA] ?: error("No stored network")
    check(hist.current.origin == second.origin && hist.previous == prior)
    val rt = restored.begin(11, netA)
    check(restored.rollback(rt, 12, hist.current) == ExternalStoreResult.Rejected)
    check(restored.rollback(rt, 11, prior) == ExternalStoreResult.Rejected)
    backend.failWrite = true
    check(restored.rollback(rt, 11, hist.current) == ExternalStoreResult.WriteFailed)
    check(restored.snapshot().networks[netA] == hist)
    backend.failWrite = false
    val retry = restored.begin(12, netA)
    check(restored.rollback(retry, 12, hist.current) == ExternalStoreResult.Saved)
    check(restored.snapshot().networks[netA]?.current == prior)
    check(restored.snapshot().highWater == second.origin)
    check(restored.observe(first, 7L) == ExternalStoreResult.Rejected)
    check(restored.observe(fixtureImport(4, changedTag = true), 7L) == ExternalStoreResult.Rejected)

    val lost = restored.begin(13, netA)
    check(restored.rollback(lost, 13, prior) == ExternalStoreResult.Saved)
    check(restored.lastWorking(restored.begin(14, netA), 14) == null)
    check(restored.snapshot().highWater == second.origin)

    // Bound network memory without polling/SSID: at most 32 entries.
    for (i in 0..32) {
        val token = restored.begin(20L + i, "%064x".format(i))
        val plan = proven(restored, token, second)
        check(restored.promote(token, token.generation, plan, 8L) == ExternalStoreResult.Saved)
    }
    check(restored.snapshot().networks.size == 32)
    check("%064x".format(0) !in restored.snapshot().networks)
    check(backend.bytes!!.size <= TypedStoreCodec.MAX_RECORD_BYTES)
    check(!restored.isBlocked())
    val corrupt = TestStoreBackend(backend.bytes!!.copyOf().also { it[10] = (it[10].toInt() xor 1).toByte() })
    val blocked = YoutubeTypedStore.open(corrupt)
    check(blocked.isBlocked() && blocked.observe(first, 9L) == ExternalStoreResult.Blocked)
    check(blocked.lastWorking(blocked.begin(1, netA), 1) == null)
    backend.uncertain = true
    check(restored.observe(fixtureImport(5), 9L) == ExternalStoreResult.Uncertain)
    check(restored.isBlocked() && restored.observe(fixtureImport(5), 10L) == ExternalStoreResult.Blocked)

    // Legacy OES1 migration preserves high-water but does not transfer old UDP-denied LKG
    // verification to stage3. A same-version explicit check rewrites the OES2 record.
    val oldWorking = ExternalWorkingCandidate(first.origin, 1, 1, 2L)
    val oldBytes = ExternalStoreCodec.encode(ExternalStoreSnapshot(first.origin, 1L,
        mapOf(netA to ExternalNetworkHistory(oldWorking, null))))
    val oldBackend = TestStoreBackend(oldBytes)
    val migrated = YoutubeTypedStore.open(oldBackend)
    check(!migrated.isBlocked() && migrated.snapshot().highWater == first.origin)
    check(migrated.lastWorking(migrated.begin(1, netA), 1) == null)
    check(oldBackend.bytes!!.contentEquals(oldBytes))
    check(migrated.observe(fixtureImport(2), 3L) == ExternalStoreResult.Rejected)
    oldBackend.failWrite = true
    check(migrated.observe(first, 1L) == ExternalStoreResult.WriteFailed)
    check(oldBackend.bytes!!.contentEquals(oldBytes))
    oldBackend.failWrite = false
    check(migrated.observe(first, 1L) == ExternalStoreResult.Saved)
    check(TypedStoreCodec.decode(oldBackend.bytes!!)!!.highWater == first.origin)
    check(ExternalStoreCodec.decode(oldBackend.bytes!!) == null)
    val typedToken = migrated.begin(2, netA)
    check(migrated.promote(typedToken, 2, proven(migrated, typedToken, first), 4L) == ExternalStoreResult.Saved)
    val v4Reload = YoutubeTypedStore.open(oldBackend)
    val v4Working = v4Reload.lastWorking(v4Reload.begin(3, netA), 3)!!
    check(v4Working.program == fixtureProgram() && v4Working.program.udpFake == 1)
    val worstProgram = TypedDpiProgram(List(11) { TypedDpiStep(TypedDpiOp.Disorder, 64, TypedDpiAnchor.SniMiddle) }, 1)
    val high = ExternalStrategyOrigin("v.9999.9999.9999", ExternalReleaseVersion(9999,9999,9999),
        "a".repeat(40), "b".repeat(40))
    val previousOrigin = high.copy(tag = "v.9999.9999.9998", version = ExternalReleaseVersion(9999,9999,9998))
    val maxHistories = (1..32).associate { i -> "%064x".format(i) to TypedNetworkHistory(
        TypedWorkingCandidate(high, i, worstProgram, 8L), TypedWorkingCandidate(previousOrigin, i, worstProgram, 7L)) }
    val maxBytes = TypedStoreCodec.encode(TypedStoreSnapshot(high, 9L, maxHistories))
    check(maxBytes.size <= TypedStoreCodec.MAX_RECORD_BYTES && TypedStoreCodec.decode(maxBytes)?.networks?.size == 32)
    println("PASS: OES1 provenance-only migration, OES2 typed LKG, max-record bytes=${maxBytes.size}")

    // Distinct store instances hold snapshots, not global state. Prove that a
    // delayed failure or manual operation cannot lower another writer's high-water.
    val shared=TestStoreBackend()
    val oldWriter=YoutubeTypedStore.open(shared)
    val newWriter=YoutubeTypedStore.open(shared)
    check(newWriter.observe(second,10L)==ExternalStoreResult.Saved)
    check(oldWriter.observe(first,11L)==ExternalStoreResult.Rejected) {
        "stale instance overwrote newer provenance"
    }
    check(YoutubeTypedStore.open(shared).snapshot().highWater==second.origin)

    // Actual same-directory atomic file and re-open on this host.
    val directory = Files.createTempDirectory("obhodus-external-store-test")
    try {
        val path = directory.resolve("external.bin")
        val disk = YoutubeExternalAtomicFile(path)
        val s = YoutubeTypedStore.open(disk)
        check(s.observe(first, 1) == ExternalStoreResult.Saved)
        val dtoken = s.begin(1, netA)
        check(s.promote(dtoken, 1, proven(s, dtoken, first), 2) == ExternalStoreResult.Saved)
        val fresh = YoutubeTypedStore.open(disk)
        val failingToken=fresh.begin(1,netA)
        val failing=fresh.lastWorking(failingToken,1) ?: error("No LKG")
        check(failing.origin==first.origin)
        val separate=YoutubeTypedStore.open(YoutubeExternalAtomicFile(path))
        check(separate.observe(second,3L)==ExternalStoreResult.Saved)
        check(fresh.rollback(failingToken,1,failing)==ExternalStoreResult.Rejected) {
            "stale rollback overwrote newer disk provenance"
        }
        check(YoutubeTypedStore.open(disk).snapshot().highWater==second.origin)
        check(YoutubeTypedStore.open(disk).snapshot().networks[netA]?.current==failing)
        check(Files.list(directory).use { it.count() } == 1L)
        Files.write(path, byteArrayOf(0), StandardOpenOption.TRUNCATE_EXISTING)
        check(YoutubeTypedStore.open(disk).isBlocked())
    } finally {
        Files.list(directory).use { it.forEach { path -> Files.deleteIfExists(path) } }
        Files.delete(directory)
    }
    println("PASS: atomic external provenance/LKG, retag/replay, write/rollback failure, Wi-Fi fencing, per-network cap and corrupt-record fail-closed; stale concurrent snapshot rejected")
}
