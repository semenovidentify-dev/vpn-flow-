package org.olcbox.app.ui.activities
fun main(){
 val p=AwgBuildPin372("v3.1.20260814","a".repeat(40),"v3.1.20260814","b".repeat(40),"h1:"+"A".repeat(43)+"=")
 val v=VersionDisplay372.fromInstalled("1.0.2",101011,p,p,true)
 check(v.panelInline102()=="1.0.2 · AmneziaWG 3.1.20260814")
 check(VersionDisplay372.fromInstalled("1.0.2",101011,null,p,false).panelInline102()=="1.0.2 · AmneziaWG версия неизвестна")
 check(VersionDisplay372.fromInstalled("1.0.2",101011,p,p,true).panelLabel=="1.0.2\nAmneziaWG 3.1.20260814")
 println("OBHODUS102_INLINE_ACTUAL_VERSION_PAIR_NO_TRUNCATION_PASS")
}
