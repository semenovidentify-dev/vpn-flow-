package org.olcbox.app.vpn

import org.olcbox.app.ui.activities.*
import java.util.Base64
import java.io.File

private val wifi = DpiNetwork(DpiPhysical.Wifi, 47, true)
private fun YoutubeTransition353.newTicket(n: DpiNetwork=wifi) =
    begin(n,123,false,false,false,false,false)

fun main(args: Array<String>) {
    val transition = YoutubeTransition353 {}
    val failed = transition.newTicket()
    check(transition.localFailure(failed))
    transition.fence()
    // Reproduce 35.7.0: the scheduled start inherited the failure latch.
    val retry = transition.newTicket()
    check(transition.target(retry) == DpiTarget.Hold)
    check(!transition.armStartupRetry(failed))
    val b = YoutubeActivationBudget369()
    check(b.claimRetry() && transition.armStartupRetry(retry))
    check(transition.select(retry.generation,123,6,443,false)==DpiFlow.Hold)
    transition.fence()
    val fixed = transition.newTicket()
    check(transition.target(fixed)==DpiTarget.WifiYoutubeOnly)
    check(transition.ready(fixed,true,true,false))
    check(transition.select(fixed.generation,123,6,443,false)==DpiFlow.LocalWifi)
    check(!transition.armStartupRetry(fixed))
    check(!b.claimRetry())
    transition.lost(47)
    check(!transition.armStartupRetry(fixed))
    check(transition.select(fixed.generation,123,6,443,false)==DpiFlow.Hold)
    for (n in listOf(wifi.copy(validated=false),wifi.copy(kind=DpiPhysical.Cellular),wifi.copy(handle=0L))) {
        val invalid = transition.newTicket(n)
        check(!transition.armStartupRetry(invalid))
        check(transition.target(invalid)==DpiTarget.Hold)
    }
    repeat(1000) { i ->
        val t = transition.newTicket(wifi.copy(handle=i.toLong()+1))
        check(transition.ready(t,true,true,false))
        transition.fence()
        check(!transition.ready(t,true,true,false) && !transition.armStartupRetry(t))
        check(transition.select(t.generation,123,17,443,false)==DpiFlow.Hold)
    }
    val raw=File(args.single()).readBytes()
    val tag="v.1.8.3"
    val pin="0815998d9ed00b9a4e44fde3642a7110b166d8fe"
    var bytes=raw
    var announced=YoutubeExternalStrategySource.blobHash(raw)
    val source=object:ExternalGitHubTransport {
        override fun latestStableRelease()=ExternalStableRelease(tag,false,false)
        override fun resolveTag(tag:String)=ExternalGitRef("refs/tags/"+tag, ExternalGitObject("commit",pin))
        override fun annotatedTag(sha:String)=error("No tag indirection")
        override fun readStrategyBlob(commitSha:String)=ExternalGitContent(YoutubeExternalStrategySource.PATH,"file",
            "base64",bytes.size,announced,Base64.getEncoder().encodeToString(bytes))
    }
    val imported=checkNotNull(YoutubeTypedStrategySource.fetch(source,null))
    check(imported.totalRows==60 && imported.candidates.size==9)
    check(YoutubeActivationBudget369.automaticCandidates(imported.candidates).size==1)
    bytes="-s1".toByteArray()
    check(YoutubeTypedStrategySource.fetch(source,null)==null)
    announced=YoutubeExternalStrategySource.blobHash(bytes)
    check(YoutubeTypedStrategySource.fetch(source,imported.origin)==null)
    for (s in listOf("-s65", "-s0", "-s1 -a2", "-s1 -a1 -a1","-s1;","-s1\n","--help","-s1 -f")) {
        check(YoutubeTypedStrategySource.parseProgram(s)==null)
    }
    val key="e".repeat(64)
    val disk=object:ExternalStoreBackend {
        var record:ByteArray?=null
        override fun read()=record
        override fun write(bytes:ByteArray){ record=bytes }
    }
    val store=YoutubeTypedStore.open(disk)
    check(store.observe(imported,100)==ExternalStoreResult.Saved)
    fun apply(row:Int,proof:TypedDpiProbeResult):ExternalStoreResult {
        val token=store.begin(3,key)
        val plan=checkNotNull(store.startProbe(token,3,imported.copy(candidates=listOf(imported.candidates[row])),100))
        val probe=checkNotNull(plan.next(3,100))
        plan.complete(probe,3,200,proof,100)
        return store.promote(token,3,plan,101+row.toLong())
    }
    check(apply(0,TypedDpiProbeResult.VerifiedBoundPlayback)==ExternalStoreResult.Saved)
    check(apply(1,TypedDpiProbeResult.Indeterminate)==ExternalStoreResult.Rejected)
    val prior=checkNotNull(store.lastWorking(store.begin(3,key),3))
    check(prior.program==imported.candidates[0].program)
    check(apply(1,TypedDpiProbeResult.VerifiedBoundPlayback)==ExternalStoreResult.Saved)
    val token=store.begin(4,key)
    check(store.rollback(token,4,prior)==ExternalStoreResult.Rejected)
    check(store.rollback(token,4,checkNotNull(store.lastWorking(token,4)))==ExternalStoreResult.Saved)
    check(store.lastWorking(store.begin(5,key),5)==prior)
    disk.record=byteArrayOf(1,2,3)
    check(YoutubeTypedStore.open(disk).isBlocked())
    for (mode in YoutubeLocalModeUi353.values()) for (phase in YoutubeStrategyUpdateUi353.values()) {
        val s=YoutubeExperimentUiState353(enabled=true,mode=mode,strategyUpdate=phase,
            canUpdateOnCurrentNetwork=mode==YoutubeLocalModeUi353.LocalWifiActive)
        check(s.toggleEnabled)
        check(s.updateEnabled==(!phase.busy && mode==YoutubeLocalModeUi353.LocalWifiActive))
        check(!s.copy(togglePending=true).updateEnabled)
        check(s.copy(enabled=false).visibleMode==YoutubeLocalModeUi353.Disabled)
    }
    println("PASS 370 retry, stale/1000, strategy 9/60, tamper, rollback, corruption, UI states")
}
