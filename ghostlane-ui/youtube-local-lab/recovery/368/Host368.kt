package org.olcbox.app.vpn

import java.nio.file.Files
import java.nio.file.Paths
import java.util.Base64

fun main(args:Array<String>) {
    val raw=Files.readAllBytes(Paths.get(args[0]))
    val tag="v.1.8.3"
    val pin="0815998d9ed00b9a4e44fde3642a7110b166d8fe"
    val file=ExternalGitContent(YoutubeExternalStrategySource.PATH,"file","base64",raw.size,
        "5863122486bcf938c51dfb15e52afd13386076b9",Base64.getEncoder().encodeToString(raw))
    val source=object:ExternalGitHubTransport {
        var current=file
        override fun latestStableRelease()=ExternalStableRelease(tag,false,false)
        override fun resolveTag(tag:String)=ExternalGitRef("refs/tags/$tag",ExternalGitObject("commit",pin))
        override fun annotatedTag(sha:String):ExternalGitObject=error("Unexpected tag")
        override fun readStrategyBlob(commitSha:String)=current.also { check(commitSha==pin) }
    }
    val snapshot=checkNotNull(YoutubeTypedStrategySource.fetch(source,null))
    check(snapshot.candidates.map{it.row}==listOf(11,12,14,25,30,35,48,58,60))
    check(snapshot.totalRows==60 && snapshot.rejectedRows==51 && snapshot.duplicates==0)
    val rows=raw.decodeToString().lines()
    for (c in snapshot.candidates) {
        check(TypedDpiProgram.fromNative(c.program.nativeTriples(),c.program.udpFake)==c.program)
        check(YoutubeTypedStrategySource.parseProgram(rows[c.row-1]+" -unknown")==null)
    }
    source.current=file.copy(sha="0".repeat(40))
    check(YoutubeTypedStrategySource.fetch(source,null)==null)
    source.current=file
    check(YoutubeTypedStrategySource.fetch(source,snapshot.origin.copy(commitSha="0".repeat(40)))==null)
    check(YoutubeTypedStrategySource.fetch(source,snapshot.origin.copy(version=ExternalReleaseVersion(2,0,0)))==null)
    val dir=Files.createTempDirectory("store")
    val path=dir.resolve("strategy.bin")
    val backend=YoutubeExternalAtomicFile(path)
    val store=YoutubeTypedStore.open(backend)
    val stale=YoutubeTypedStore.open(backend)
    check(store.observe(snapshot,100)==ExternalStoreResult.Saved)
    check(stale.observe(snapshot,101)==ExternalStoreResult.Rejected)
    val k="3".repeat(64)
    fun promote(index:Int):TypedWorkingCandidate {
        val token=store.begin(7,k)
        val choice=snapshot.copy(candidates=listOf(snapshot.candidates[index]))
        val plan=checkNotNull(store.startProbe(token,7,choice,200))
        val t=checkNotNull(plan.next(7,201))
        check(plan.complete(t,7,302,TypedDpiProbeResult.VerifiedBoundPlayback,95))
        check(store.promote(token,7,plan,500)==ExternalStoreResult.Saved)
        return checkNotNull(store.lastWorking(store.begin(8,k),8))
    }
    val a=promote(0)
    val b=promote(1)
    check(store.rollback(store.begin(9,k),9,a)==ExternalStoreResult.Rejected)
    check(store.rollback(store.begin(10,k),10,b)==ExternalStoreResult.Saved)
    val loaded=YoutubeTypedStore.open(backend)
    check(loaded.lastWorking(loaded.begin(11,k),11)==a)
    val bytes=Files.readAllBytes(path)
    for (n in 0 until bytes.size) check(TypedStoreCodec.decode(bytes.copyOf(n))==null)
    Files.write(path,bytes.drop(1).toByteArray())
    check(YoutubeTypedStore.open(backend).isBlocked())
    val timeout=YoutubeTypedProbePlan(snapshot.candidates,8,0)
    val ticket=checkNotNull(timeout.next(8,1))
    check(!timeout.complete(ticket,8,7000,TypedDpiProbeResult.VerifiedBoundPlayback,100))
    check(timeout.winner(8)==null)
    val retired=YoutubeTypedProbePlan(snapshot.candidates,8,0)
    val old=checkNotNull(retired.next(8,1))
    check(!retired.complete(old,9,10,TypedDpiProbeResult.VerifiedBoundPlayback,5))
    check(retired.winner(8)==null)
    println("CORPUS_60_ACCEPT_9_REJECT_51_ROLLBACK_ATOMIC_TRUNCATION_OWNERSHIP PASS")
    var revokes=0
    val policy=YoutubeTransition353{revokes++}
    val wifi=DpiNetwork(DpiPhysical.Wifi,44L,true)
    val cell=DpiNetwork(DpiPhysical.Cellular,23L,true)
    val uid=10880
    repeat(1000) {
        val gen=policy.begin(wifi,uid,true,true,false,false,false)
        check(policy.ready(gen,false,true,true))
        check(policy.select(gen.generation,uid,6,443,true)==DpiFlow.LocalWifi)
        check(policy.select(gen.generation,uid,17,443,true)==DpiFlow.LocalWifi)
        check(policy.select(gen.generation,uid,17,53,true)==DpiFlow.Rtc)
        check(policy.select(gen.generation,uid+1,6,443,true)==DpiFlow.Baseline)
        check(policy.select(gen.generation,-1,6,443,true)==DpiFlow.Rtc)
        policy.lost(44L)
        check(!policy.ready(gen,false,true,true))
        check(policy.select(gen.generation,uid,6,443,true)==DpiFlow.Hold)
        val next=policy.begin(cell,uid,true,true,false,false,false)
        check(!policy.ready(next,false,true,true))
        check(policy.ready(next,false,false,true))
        check(policy.select(next.generation,uid,6,443,false)==DpiFlow.Hold)
        check(policy.select(next.generation,uid,6,443,true)==DpiFlow.Rtc)
        for (blocked in 0..3) {
            val t=policy.begin(wifi,if(blocked==0)null else uid,true,true,blocked==1,blocked==2,blocked==3)
            check(!policy.ready(t,false,true,true))
        }
    }
    check(revokes==7000)
    val slot=UpdateSlot368()
    val owner=Any()
    check(!slot.request())
    slot.attach(owner){true}
    check(slot.request())
    slot.detach(owner)
    check(!slot.request())
    for(mask in 0..127) {
        fun flag(bit:Int)=(mask and (1 shl bit))!=0
        check(youtubeWifi368(flag(0),flag(1),flag(2),flag(3),flag(4),flag(5),flag(6))==(mask==57))
    }
    println("1000_WIFI_LOSS_CELLULAR_UID_HOLD_MANAGED_AND_128_NETWORK_MASKS PASS")
}
