package org.olcbox.app.vpn.service
fun main(){
 var n=0
 val bits=listOf(false,true)
 for(owner in bits) for(from in bits) for(to in listOf(null,true,false)) for(auto in bits)
 for(valid in bits) for(consent in bits) for(profile in bits) for(live in bits) for(reg in bits)
 for(cleaning in bits) for(lost in bits){
   val accept=SessionPolicy37.accept(3L,if(live)3L else 4L,reg,cleaning,lost)
   check(accept==(live && reg && !cleaning && !lost))
   val action=handoff108(accept&&owner,from,to,auto,valid,consent,profile)
   check((action==Move108.Switch)==(owner && accept && consent && to!=null && from!=to &&
     (!auto||!to) && valid && profile))
   if(accept&&owner&&(!consent||to==null))check(action==Move108.Stop)
   if(!accept||!owner)check(action==Move108.Keep)
   n++
 }
 println("HANDOFF_108_OK $n")
}