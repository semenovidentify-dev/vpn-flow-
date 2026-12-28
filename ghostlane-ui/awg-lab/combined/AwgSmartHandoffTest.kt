package org.olcbox.app.vpn.service.engine
fun main(){
 val good=listOf(true,true,true,true,true,true,true)
 fun decide(s:List<Boolean>)=AwgSmartHandoffPolicyLab.maySwitchToRtc(s[0],s[1],s[2],s[3],s[4],s[5],s[6])
 check(decide(good))
 for(i in good.indices)check(!decide(good.mapIndexed{j,b->if(i==j)false else b}))
 check(!decide(listOf(false,false,false,true,true,true,true))) // explicit OFF / foreign owner
 println("AWG_EXPLICIT_LTE_HANDOFF_MATRIX_PASS")
}
