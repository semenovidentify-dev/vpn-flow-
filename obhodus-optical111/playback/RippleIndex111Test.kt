package org.olcbox.app.ui.features.home
fun main(){val p=RippleIndex111;check(p.COUNT==984)
 val all=(0 until p.COUNT).map{Triple(p.path(it),p.left(it),p.top(it))};check(all.toSet().size==984);check(all.map{it.first}.toSet().size==260)
 check(all.all{it.second in listOf(2,646)&&it.third in listOf(2,964)})
 for(ms in 0L..30000L){val ns=ms*1_000_000L;val b=p.gate(ns);check(b%6==0L&&b*1000>=30*ms&&(b-6)*1000<30*ms);check(p.tick(ns)==ms*30/1000);check(p.position(b-1,b,false,false)==p.waiting(b-1));check(p.position(b,b,false,false)==p.waiting(b));check(p.position(b+41,b,true,false)>=0);check(p.position(b+42,b,true,false)==p.ON);check(p.position(b+12,b,false,true)==p.OFF);for(t in 0L..42L){ val id=p.position(b+t,b,true,false);check(id==p.ON||id in 0 until 984)}}
 check(p.waiting(12)==p.waiting(162));check(p.waiting(161)==161);check(p.returnOff(42)==p.OFF)
 val branch=p.position(0,0,true,false);val held=0;val current=12;val next=16;val wanted=p.wants(held,current,next,branch);check(wanted.size==3&&p.path(branch) in wanted&&p.path(next) !in wanted)
 println("OBHODUS111_FIXED_RATE_PHASE_CACHE_PASS")}
