package org.olcbox.app.ui.activities

/** Host-only test source; not compiled during user's release hold. */
fun main(){
    val a="a".repeat(40);val b="b".repeat(40);val sum="h1:"+"A".repeat(43)+"="
    val pin=AwgBuildPin372("v3.2.20261201",a,"v3.1.20261101",b,sum)
    val v=VersionDisplay372.fromInstalled("36.0.12",100612,pin,pin,true)
    check(v.appVersionName=="36.0.12"&&v.appVersionCode==100612L)
    check(v.awgGoTag=="v3.1.20261101"&&!v.awgLabel.contains("3.2.20261201"))
    check(VersionDisplay372.fromInstalled("36.0.12",100612,pin,pin,false).awgGoTag==null)
    check(VersionDisplay372.fromInstalled("36.0.12",100612,null,pin,true).awgGoTag==null)
    check(VersionDisplay372.fromInstalled("36.0.12",100612,pin,pin.copy(goCommit=a),true).awgGoTag==null)
    check(VersionDisplay372.fromInstalled("36.0.12",100612,pin.copy(goTag="ghostlane"),pin.copy(goTag="ghostlane"),true).awgGoTag==null)
    check(VersionDisplay372.fromInstalled(null,null,pin,pin,true).appVersionText=="версия неизвестна")
    val updated=pin.copy(goTag="v4.0.20270101",goCommit=a)
    check(VersionDisplay372.fromInstalled("36.0.13",100613,updated,updated,true).awgGoTag==updated.goTag)
    println("INSTALLED_VERSION_DISPLAY_372_MATRIX_PASS")
}
