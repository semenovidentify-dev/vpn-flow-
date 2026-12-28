package org.olcbox.app.vpn
fun main(){
 val transitions=YoutubeTransition353{}
 val wifi=DpiNetwork(DpiPhysical.Wifi,123L,true)
 val t=transitions.begin(wifi,10023,true,true,false,false,false)
 check(transitions.ready(t,false,true,true))
 // Known official app is the only one with direct local admission.
 check(transitions.select(t.generation,10023,6,443,true)==DpiFlow.LocalWifi)
 check(transitions.select(t.generation,10023,17,443,true)==DpiFlow.LocalWifi)
 check(transitions.select(t.generation,10023,17,53,true)==DpiFlow.Rtc)
 check(transitions.select(t.generation,10024,6,443,true)==DpiFlow.Baseline)
 check(transitions.select(t.generation,null,6,443,true)==DpiFlow.Rtc)
 check(transitions.select(t.generation,-1,17,53,true)==DpiFlow.Rtc)
 check(transitions.select(t.generation,null,6,443,false)==DpiFlow.Hold)
 transitions.fence()
 check(transitions.select(t.generation,10023,6,443,true)==DpiFlow.Hold)
 val u=transitions.begin(wifi,10023,true,true,false,false,false)
 check(transitions.ready(u,false,false,true))
 check(transitions.select(u.generation,10023,6,443,true)==DpiFlow.Rtc)
 check(transitions.select(u.generation,null,17,53,true)==DpiFlow.Rtc)
 transitions.lost(123L)
 check(transitions.select(u.generation,10023,6,443,true)==DpiFlow.Hold)
 println("AWG_COMBINED_YOUTUBE_CLASSIFIER_PASS")
}
