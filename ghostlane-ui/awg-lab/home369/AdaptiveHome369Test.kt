package org.olcbox.app.ui.features.home

fun main(){
    val d=ObhodusPhase.Disconnected; val c=ObhodusPhase.Connected; val s=ObhodusPhase.Connecting
    val r=ObhodusPhase.Reconnecting; val f=ObhodusPhase.Failed; val t=ObhodusPhase.Stopping
    val wifi=AdaptiveRoute369.Wifi;val lte=AdaptiveRoute369.Lte
    fun pick(w:ObhodusPhase=d,l:ObhodusPhase=d,g:ObhodusPhase=d,n:AdaptiveRoute369?=wifi,wr:Boolean?=true,lr:Boolean=true)=adaptiveChoice369(w,l,g,n,wr,lr)
    check(pick().action==AdaptiveAction369.Start&&!pick().active)
    check(pick(n=lte).route==lte)
    check(pick(n=null).action==AdaptiveAction369.NoNetwork)
    check(pick(wr=null).action==AdaptiveAction369.Wait)
    check(pick(wr=false).action==AdaptiveAction369.Configure)
    check(pick(n=lte,lr=false).action==AdaptiveAction369.Configure)
    check(pick(w=c,g=c,n=lte).let{it.route==wifi&&it.active&&it.action==AdaptiveAction369.Stop})
    check(pick(l=c,g=c,n=wifi).let{it.route==lte&&it.active})
    check(pick(w=s,g=s,n=lte).let{it.route==wifi&&it.action==AdaptiveAction369.Cancel&&!it.active})
    check(pick(w=f,g=r,n=lte).let{it.route==wifi&&it.failed&&!it.active})
    check(pick(w=c,g=r).action==AdaptiveAction369.Cancel)
    check(pick(g=c,n=lte).let{it.route==AdaptiveRoute369.Legacy&&it.active})
    check(pick(g=s,n=wifi).action==AdaptiveAction369.Cancel)
    check(pick(w=s,l=s,n=lte).action==AdaptiveAction369.Cancel)
    check(pick(w=t,g=c).action==AdaptiveAction369.Wait)
    check(pick(g=f).let{it.action==AdaptiveAction369.Start&&it.failed&&!it.active})
    check(!adaptiveTap369(pick(),pick(n=lte)))
    check(!adaptiveTap369(pick(),pick(w=c,g=c)))
    check(!adaptiveTap369(pick(w=c,g=c),pick()))
    check(adaptiveTap369(pick(w=c,g=c),pick(l=s,g=s)))
    // Actual global proof must win over the optimistic/lagging owner phase.
    check(adaptiveDisplayPhase369(pick(w=c,g=s),s,c,d)==s)
    check(adaptiveDisplayPhase369(pick(w=f,g=c),c,f,d)==f)
    check(adaptiveDisplayPhase369(pick(w=c,g=c),c,c,d)==c)
    check(adaptiveBlock369(pick(),false,true)==AdaptiveBlock369.None)
    check(adaptiveBlock369(pick(n=lte),false,true)==AdaptiveBlock369.RoomFull)
    check(adaptiveBlock369(pick(l=c,g=c),false,true)==AdaptiveBlock369.None)
    check(adaptiveBlock369(pick(),true,false)==AdaptiveBlock369.SystemManaged)
    var count=0
    for(w in ObhodusPhase.entries) for(l in ObhodusPhase.entries) for(g in ObhodusPhase.entries)
      for(n in listOf(null,wifi,lte)) for(wr in listOf(null,false,true)) for(lr in listOf(false,true)){
        val a=pick(w,l,g,n,wr,lr);count++
        if(a.action==AdaptiveAction369.Start||a.action==AdaptiveAction369.Configure)
            check(w==d&&l==d&&(g==d||g==f)&&a.route==n&&n!=null)
        if(a.active)check(g==c&&a.action==AdaptiveAction369.Stop&&!a.failed)
        check((adaptiveDisplayPhase369(a,g,w,l)==c)==a.active)
        check(adaptiveBlock369(a,true,false)==AdaptiveBlock369.SystemManaged)
        check((adaptiveBlock369(a,false,true)==AdaptiveBlock369.RoomFull)==(a.route==lte&&a.action==AdaptiveAction369.Start))
        if(g==t||w==t||l==t)check(a.action==AdaptiveAction369.Wait)
      }
    // Synthetic delivery: default-only reroute, VPN default callback, old late
    // callbacks after close/reopen, duplicate events and handoff ownership.
    val epochs=ObserverEpoch369(); val first=epochs.open(); var effective:AdaptiveRoute369?=wifi
    var shown:AdaptiveChoice369?=null;var updates=0
    fun deliver(token:Long,w:ObhodusPhase=d,l:ObhodusPhase=d,g:ObhodusPhase=d){
        if(!epochs.isCurrent(token))return
        val next=pick(w,l,g,effective)
        if(next!=shown){shown=next;updates++}
    }
    deliver(first);deliver(first);check(updates==1&&shown?.route==wifi)
    effective=lte;deliver(first);check(updates==2&&shown?.route==lte)
    // VPN default payload ignored: physical snapshot plus live owner's state.
    deliver(first,c,d,c);check(updates==3&&shown?.route==wifi&&shown?.active==true)
    epochs.close();effective=wifi;deliver(first);check(updates==3)
    val second=epochs.open();deliver(first);check(updates==3);deliver(second);check(updates==4)
    epochs.close();deliver(second);check(updates==4)
    println("ADAPTIVE_HOME_369_MATRIX_PASS $count; CALLBACK_ORDER_PASS")
}
