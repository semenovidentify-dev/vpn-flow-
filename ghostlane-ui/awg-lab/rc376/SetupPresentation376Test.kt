package org.olcbox.app.ui.features.home

fun main() {
    val off=ObhodusPhase.Disconnected
    var checks=0
    // Exact real adaptive choice policy, no synthetic ready/owner assumptions.
    for(wifi in ObhodusPhase.entries)for(lte in ObhodusPhase.entries)
        for(global in ObhodusPhase.entries)for(effective in listOf(null,AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte))
        for(wifiReady in listOf(null,false,true))for(lteReady in listOf(false,true))
        for(empty in listOf(null,false,true)) {
            val c=adaptiveChoice369(wifi,lte,global,effective,wifiReady,lteReady)
            val mode=setupPresentation376(c,wifiReady,empty,lteReady)
            val eligible=!c.active&&!c.failed&&(c.action==AdaptiveAction369.Configure||c.action==AdaptiveAction369.NoNetwork)
            val expected=when {
                !eligible||wifiReady==true||lteReady||empty==false -> SetupPresentation376.Existing
                wifiReady==false&&empty==true -> SetupPresentation376.ConfigureVpn
                else -> SetupPresentation376.Checking
            }
            check(mode==expected)
            check(setupTap376(mode,true)==SetupTap376.Ignore)
            check(setupTap376(mode,false)==when(mode){
                SetupPresentation376.Existing->SetupTap376.ExistingAction
                SetupPresentation376.Checking->SetupTap376.Ignore
                SetupPresentation376.ConfigureVpn->SetupTap376.OpenConnections
            })
            if(mode==SetupPresentation376.ConfigureVpn){
                check(wifi==off&&lte==off&&global==off)
                check(wifiReady==false&&empty==true&&!lteReady)
                check(c.action!=AdaptiveAction369.Start)
            }
            checks++
        }
    for(n in listOf(null,AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)){
        val clean=adaptiveChoice369(off,off,off,n,false,false)
        check(setupPresentation376(clean,false,true)==SetupPresentation376.ConfigureVpn)
        check(setupTap376(setupPresentation376(clean,false,true),false)==SetupTap376.OpenConnections)
        check(setupPresentation376(clean,false,false)==SetupPresentation376.Existing)
        // Existing Wi-Fi profile, migrated/partial LTE profile and pending reads.
        check(setupPresentation376(clean,true,true)==SetupPresentation376.Existing)
        check(setupPresentation376(clean,false,null)==SetupPresentation376.Checking)
        check(setupPresentation376(clean,null,true)==SetupPresentation376.Checking)
    }
    for(loc in listOf(false,true))for(refused in listOf(false,true))
        for(withdrawn in listOf(false,true))for(selected in listOf(false,true))
            check(emptyLocationInventory376(loc,refused,withdrawn,selected)==! (loc||refused||withdrawn||selected))
    val lteMissing=adaptiveChoice369(off,off,off,AdaptiveRoute369.Lte,true,false)
    check(lteMissing.action==AdaptiveAction369.Configure&&setupPresentation376(lteMissing,true,true)==SetupPresentation376.Existing)
    val wifiMissing=adaptiveChoice369(off,off,off,AdaptiveRoute369.Wifi,false,true)
    check(wifiMissing.action==AdaptiveAction369.Configure&&setupPresentation376(wifiMissing,false,false)==SetupPresentation376.Existing)
    val stop=adaptiveChoice369(ObhodusPhase.Connected,off,ObhodusPhase.Connected,null,false,false)
    check(stop.action==AdaptiveAction369.Stop&&setupPresentation376(stop,false,true)==SetupPresentation376.Existing)
    println("RC6_CLEAN_SETUP_BOTH_TRANSPORTS_OFFLINE_PARTIAL_MIGRATION_OWNED_ACTION_PASS $checks")
}
