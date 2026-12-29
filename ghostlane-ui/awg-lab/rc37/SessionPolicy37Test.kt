package org.olcbox.app.vpn.service
fun main(){
    var accepted = 0
    for (epoch in 1L..3L) for (flags in 0..7) {
        val ok = SessionPolicy37.accept(epoch,2L,flags and 1 != 0,flags and 2 != 0,flags and 4 != 0)
        check(ok == (epoch==2L && flags==1))
        if (ok) accepted++
    }
    check(accepted==1)
    val c = SessionClock37()
    check(c.elapsed(900)==null)
    c.update(false,true,910)
    check(c.elapsed(920)==null)
    c.update(true,false,1000)
    check(c.elapsed(999)==0L)
    c.update(true,false,2000)
    check(c.elapsed(2200)==1200L)
    c.update(false,true,2600)
    c.update(true,false,3500)
    check(c.elapsed(3700)==2700L)
    c.update(false,false,3800)
    check(c.elapsed(3900)==null)
    c.update(true,false,4000)
    check(c.elapsed(4100)==100L)
    println("RC37_CALLBACK_MATRIX_24_AND_MONOTONIC_SESSION_PASS")
}
