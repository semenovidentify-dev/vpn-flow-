package org.olcbox.app.ui.activities

fun main() {
    val p=AwgBuildPin372("v3.1.20260814","a".repeat(40),"v3.1.20260814","b".repeat(40),"h1:"+"A".repeat(43)+"=")
    val rc=VersionDisplay372.fromInstalled("37.0.0-rc.3",101003,p,p,true)
    check(rc.panelLabel=="37 RC\nAmneziaWG 3.1.20260814")
    check(rc.appVersionText=="37.0.0-rc.3")
    val unknown=VersionDisplay372.fromInstalled("37.0.0-rc.3",101003,null,p,false)
    check(unknown.panelLabel=="37 RC\nAmneziaWG версия неизвестна")
    val stable=VersionDisplay372.fromInstalled("36.0.11",100611,p,p,true)
    check(stable.panelLabel=="36.0.11\nAmneziaWG 3.1.20260814")
    println("RC3_PANEL_VERSION_LABEL_ACTUAL_PROVENANCE_PASS")
}
