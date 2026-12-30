package org.olcbox.app.vpn.service.engine
fun main(){
 var n=0
 for(a in listOf(false,true))for(l in listOf(false,true))for(i in listOf(false,true))for(e in listOf(false,true))for(now in listOf(-1L,0L,149L,150L,151L,1000L))for(last in listOf(null,0L,1L,1000L,1001L)){
    val expected=a&&l&&i&&e&&now>=0&&(last==null||(now>=last&&now-last>=150))
    check(tileHapticAllowed116(a,l,i,e,now,last)==expected);n++
 }
 println("OBHODUS116_ACCEPTED_TOUCH_POLICY_PASS $n")
}
