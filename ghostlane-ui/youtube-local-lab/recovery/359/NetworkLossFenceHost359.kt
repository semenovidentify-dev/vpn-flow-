package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.UpstreamNetworkSelector
import org.olcbox.app.vpn.UpstreamTransport

fun main() {
    val f = NetworkLossFence359<String, String>()
    check(f.advance(1)==null)
    val a = NetworkLossFence359.Loss("A",1L)
    check(f.install(a,"loss-A").accepted)
    val candidates = arrayOf("A","B")
    fun choose(excluded:String?) = UpstreamNetworkSelector.selectBest(candidates,excluded) {
        UpstreamNetworkSelector.priority(it=="A",true,UpstreamTransport.Wifi)
    }
    check(choose(null)=="A") // baseline stale OS snapshot wins
    check(!f.canSelectReturned(1,a,"B"))
    check(choose(a.network.takeUnless { f.canSelectReturned(1,a,"B") })=="B")
    check(!f.canSelectReturned(1,a,"A"))
    f.noteAvailable(1,a,"A") // genuine onAvailable even before caps arrive
    check(f.canSelectReturned(1,a,"A"))
    check(choose(a.network.takeUnless { f.canSelectReturned(1,a,"A") })=="A")
    check(!f.canSelectReturned(1,a,"B"))
    check(f.snapshot(1)===a && f.job(1)=="loss-A")
    val b = NetworkLossFence359.Loss("B",1L)
    check(f.install(b,"loss-B").previous=="loss-A")
    check(!f.resolve(1,a).accepted)
    check(f.owns(b))
    check(!f.canSelectReturned(1,b,"B"))
    f.noteAvailable(1,a,"A")
    check(!f.canSelectReturned(1,b,"B"))
    check(f.resolve(1,b).previous=="loss-B")
    check(f.snapshot(1)==null)
    check(f.install(a,"loss-A").accepted)
    check(f.advance(2)=="loss-A")
    check(!f.install(a,"stale").accepted && !f.resolve(1,a).accepted)
    check(f.resolve(2,null).accepted)
    check(f.snapshot(2)==null)
    println("OBHODUS_359_NETWORK_LOSS_FENCE_HOST_PASS")
}
