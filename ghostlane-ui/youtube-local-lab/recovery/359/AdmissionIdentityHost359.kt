package org.olcbox.app.vpn.service
import org.olcbox.app.vpn.AdmissionIdentity359
fun main(){
    val r=AdmissionIdentity359("Wifi-A",7L,"127.0.0.1",10808,"user" to "secret")
    fun test(n:String?="Wifi-A",g:Long=7,h:String="127.0.0.1",p:Int=10808,login:Pair<String,String> = "user" to "secret") =
        r.matches(n,g,h,p,login)
    check(test())
    check(!test(n="Wifi-B") && !test(n=null))
    check(!test(g=8) && !test(h="localhost") && !test(p=10809))
    check(!test(login="different" to "secret") && !test(login="user" to "different"))
    check(!r.toString().contains("secret"))
    println("OBHODUS_359_ADMISSION_IDENTITY_HOST_PASS")
}
