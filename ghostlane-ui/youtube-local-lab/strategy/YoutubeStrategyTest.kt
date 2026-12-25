package org.olcbox.app.vpn

import java.security.KeyPairGenerator
import java.security.Signature

fun main(args: Array<String>) {
    externalStrategyTest(args)
    // Random ephemeral TEST-ONLY keys: no production private keys or fixed credentials.
    val pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
    val key = pair.public.encoded
    fun signed(raw: String): SignedYoutubePack {
        val bytes = raw.toByteArray(Charsets.US_ASCII)
        val s = Signature.getInstance("Ed25519")
        s.initSign(pair.private)
        s.update("Obhodus strategy pack signature v1\u0000".toByteArray(Charsets.US_ASCII))
        s.update(bytes)
        return SignedYoutubePack(bytes, s.sign())
    }
    fun manifest(version: Long, extra: String = "strategy=split1|1\nstrategy=split4|4\n") =
        "obhodus-youtube-strategies-v1\nversion=$version\nengine=byedpi-0.17.3-wifi-lab-1\nissued=1800000000\n$extra"
    val candidate = signed(manifest(1))
    val valid = VerifiedYoutubePack.verify(candidate, key)
    check(valid?.version == 1L)
    check(valid?.definitions()?.size == 2)
    val mutated = candidate.payload().also { it[0] = 'x'.code.toByte() }
    check(VerifiedYoutubePack.verify(SignedYoutubePack(mutated, candidate.signature()), key) == null)
    val other = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
    check(VerifiedYoutubePack.verify(candidate, other.public.encoded) == null)
    for (bad in listOf(
        manifest(1, "strategy=split1|0\n"), manifest(1, "strategy=split1|3\n"),
        manifest(1, "strategy=split1|33\n"), manifest(1, "strategy=split1|01\n"),
        manifest(1, "strategy=split1|1\nstrategy=split1|4\n"),
        manifest(1, "strategy=split1|1\nurl=https://bad\n"),
        manifest(1, "strategy=split1|1|--udp\n"),
        manifest(1).replace("engine=byedpi-0.17.3", "engine=byedpi-0.17.4"),
        manifest(1).replace("version=1", "version=01"),
        manifest(1).replace("issued=1800000000", "issued=253402300800"),
        manifest(1).replace("\n", "\r\n"),
        manifest(1).dropLast(1),
        manifest(1, (1..9).joinToString("") { "strategy=s$it|1\n" })
    )) check(VerifiedYoutubePack.verify(signed(bad), key) == null) { "Accepted invalid manifest" }

    val r = YoutubeStrategyRegistry(key)
    val networkA = "a".repeat(64)
    val networkB = "b".repeat(64)
    check(r.info().status == StrategyStatus.BuiltIn)
    check(YoutubeStrategyRegistry(null).install(candidate, 1800000001) == StrategyInstallResult.Invalid)
    check(r.install(candidate, 1800000001) == StrategyInstallResult.Installed)
    check(r.info().status == StrategyStatus.Candidate)
    check(r.install(candidate, 1800000001) == StrategyInstallResult.AlreadyInstalled)
    check(r.install(signed(manifest(2)), 1800000002) == StrategyInstallResult.UnconfirmedCandidate)
    val a1 = r.begin(1, networkA, "split4")
    r.revoke()
    check(!r.outcome(a1, StrategyOutcome.ConfirmedPlayback))
    val a2 = r.begin(2, networkA, "split4")
    check(!r.outcome(a2, StrategyOutcome.Inconclusive))
    check(r.info().status == StrategyStatus.Candidate)
    check(r.outcome(a2, StrategyOutcome.ConfirmedPlayback))
    check(r.begin(3, networkA).strategy.id == "split4")
    check(r.begin(4, networkB).strategy.id == "split1")
    r.revoke()
    check(r.install(signed(manifest(2)), 1800000002) == StrategyInstallResult.Installed)
    val b = r.begin(5, networkB)
    check(r.outcome(b, StrategyOutcome.ConfirmedLocalStrategyFailure))
    check(r.info().status == StrategyStatus.RolledBack && r.info().version == 1L)
    check(r.install(signed(manifest(2)), 1800000003) == StrategyInstallResult.Stale)
    check(r.begin(6, networkA).strategy.id == "split4")
    r.revoke()

    val record = YoutubeStrategySnapshotCodec.encode(r.snapshot())
    val decoded = YoutubeStrategySnapshotCodec.decode(record) ?: error("Decode failed")
    val restored = YoutubeStrategyRegistry(key)
    check(restored.restore(decoded))
    check(restored.info().version == 1L && restored.info().updated == 1800000002L)
    check(restored.install(signed(manifest(2)), 1800000003) == StrategyInstallResult.Stale)
    check(restored.begin(8, networkA).strategy.id == "split4")
    check(!restored.outcome(b, StrategyOutcome.ConfirmedPlayback))
    check(YoutubeStrategySnapshotCodec.decode(record + byteArrayOf(0)) == null)
    check(YoutubeStrategySnapshotCodec.decode(record.copyOf(10)) == null)
    check(!YoutubeStrategyRegistry(other.public.encoded).restore(decoded))

    val fresh = YoutubeStrategyRegistry(key)
    check(fresh.install(candidate, 1800000001) == StrategyInstallResult.Installed)
    check(fresh.outcome(fresh.begin(1, null), StrategyOutcome.ConfirmedLocalStrategyFailure))
    check(fresh.info().status == StrategyStatus.RolledBack && fresh.info().version == 0L)
    check(fresh.install(candidate, 1800000002) == StrategyInstallResult.Stale)
    println("PASS: strict signed strategy packs, replay fence, candidate/LKG/builtin rollback, Wi-Fi memory, bounded snapshot")
}
