package org.olcbox.app.vpn.service.engine
fun main(){
 check(AwgDirectPolicy366.eligible(37,true,false,false,false))
 check(!AwgDirectPolicy366.eligible(28,true,false,false,false))
 check(!AwgDirectPolicy366.eligible(37,false,true,false,false))
 check(!AwgDirectPolicy366.eligible(37,true,true,false,false))
 check(!AwgDirectPolicy366.eligible(37,true,false,true,false))
 check(!AwgDirectPolicy366.eligible(37,true,false,false,true))
 for(global in listOf(false,true))for(rules in listOf(false,true))for(youtube in listOf(false,true))for(kill in listOf(false,true))
  check(AwgDirectPolicy366.eligible(33,global,rules,youtube,kill)==(global&&!rules&&!youtube&&!kill))
 check(AwgDirectPolicy366.reason(37,false,true,false,false)=="routing_mode")
 check(AwgDirectPolicy366.reason(37,true,true,false,false)=="custom_routing_rules")
 check(AwgDirectPolicy366.reason(37,true,false,true,false)=="youtube_enabled")
 check(AwgDirectPolicy366.reason(37,true,false,false,true)=="kill_switch")
 println("AWG_DIRECT_POLICY_STRICT_CAPABILITY_MATRIX_PASS")
}
