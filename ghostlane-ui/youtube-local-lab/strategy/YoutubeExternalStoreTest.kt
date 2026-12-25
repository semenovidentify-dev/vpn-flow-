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

private fun fixtureImport(version: Int, row: Int = 1, changedTag: Boolean = false): ExternalStrategyImport {
    val tag = "v.1.8.$version"
    val origin = ExternalStrategyOrigin(tag, ExternalReleaseVersion(1, 8, version),
        (if (changedTag) "c" else "a").repeat(40), "b".repeat(40))
    return ExternalStrategyImport(origin, 1, 0, 0, 1, 1, listOf(ExternalStrategyCandidate(origin, row, 1)))
}
private fun proven(store: YoutubeExternalStore, token: ExternalWifiStoreToken,
                   update: ExternalStrategyImport): YoutubeExternalProbePlan {
    val p = store.startProbe(token, token.generation, update, 0L) ?: error("No plan")
    val attempt = p.next(token.generation, 0L) ?: error("No candidate")
    check(p.complete(attempt, token.generation, 200L, ExternalProbeResult.VerifiedBoundPlayback, 200L))
    return p
}
fun main() {
    val backend = TestStoreBackend()
    val store = YoutubeExternalStore.open(backend)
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
    check(YoutubeExternalStore.open(backend).snapshot().networks[netA]?.current == prior)
    backend.failWrite = false

    val t = store.begin(10, netA)
    val p = proven(store, t, second)
    check(store.promote(t, 10, p, 6L) == ExternalStoreResult.Saved)
    val restored = YoutubeExternalStore.open(backend)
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
    check(backend.bytes!!.size <= ExternalStoreCodec.MAX_RECORD_BYTES)
    check(!restored.isBlocked())
    val corrupt = TestStoreBackend(backend.bytes!!.copyOf().also { it[10] = (it[10].toInt() xor 1).toByte() })
    val blocked = YoutubeExternalStore.open(corrupt)
    check(blocked.isBlocked() && blocked.observe(first, 9L) == ExternalStoreResult.Blocked)
    check(blocked.lastWorking(blocked.begin(1, netA), 1) == null)
    backend.uncertain = true
    check(restored.observe(fixtureImport(5), 9L) == ExternalStoreResult.Uncertain)
    check(restored.isBlocked() && restored.observe(fixtureImport(5), 10L) == ExternalStoreResult.Blocked)

    // Actual same-directory atomic file and re-open on this host.
    val directory = Files.createTempDirectory("obhodus-external-store-test")
    try {
        val path = directory.resolve("external.bin")
        val disk = YoutubeExternalAtomicFile(path)
        val s = YoutubeExternalStore.open(disk)
        check(s.observe(first, 1) == ExternalStoreResult.Saved)
        val dtoken = s.begin(1, netA)
        check(s.promote(dtoken, 1, proven(s, dtoken, first), 2) == ExternalStoreResult.Saved)
        val fresh = YoutubeExternalStore.open(disk)
        check(fresh.lastWorking(fresh.begin(1, netA), 1)?.origin == first.origin)
        check(Files.list(directory).use { it.count() } == 1L)
        Files.write(path, byteArrayOf(0), StandardOpenOption.TRUNCATE_EXISTING)
        check(YoutubeExternalStore.open(disk).isBlocked())
    } finally {
        Files.list(directory).use { it.forEach { path -> Files.deleteIfExists(path) } }
        Files.delete(directory)
    }
    println("PASS: atomic external provenance/LKG, retag/replay, write/rollback failure, Wi-Fi fencing, per-network cap and corrupt-record fail-closed")
}
