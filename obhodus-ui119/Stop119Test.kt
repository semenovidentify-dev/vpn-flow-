package org.olcbox.app.ui.features.home

fun main() {
    var count=0
    val d=ObhodusPhase.Disconnected; val c=ObhodusPhase.Connected
    val s=ObhodusPhase.Stopping; val p=ObhodusPhase.Connecting
    fun mode(phase:ObhodusPhase,active:Boolean)=ringMode37(when(phase){
        ObhodusPhase.Disconnected->RingPhase37.Idle
        ObhodusPhase.Connecting->RingPhase37.Connecting
        ObhodusPhase.Reconnecting->RingPhase37.Reconnecting
        ObhodusPhase.Connected->RingPhase37.Connected
        ObhodusPhase.Stopping->RingPhase37.Stopping
        ObhodusPhase.Failed->RingPhase37.Failed
    },false,active)
    // The existing route selection, accepted stop presentation and truthful
    // service state are unchanged on both Wi-Fi and LTE.
    for(route in listOf(AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)) {
        val wifi=if(route==AdaptiveRoute369.Wifi)c else d
        val lte=if(route==AdaptiveRoute369.Lte)c else d
        val choice=adaptiveChoice369(wifi,lte,c,route,true,true)
        check(choice.active&&choice.action==AdaptiveAction369.Stop)
        check(mode(adaptiveDisplayPhase369(choice,c,wifi,lte),choice.active)==RingMode37.On)
        for(accept in listOf(false,true)) {
            var clearStartIntent=0
            check(visualDispatch114({accept}){clearStartIntent++}==accept)
            check(clearStartIntent==if(accept)1 else 0)
            val presented=stopPresentation102(accept,c,wifi,lte)
            val stopChoice=adaptiveChoice369(wifi,lte,presented,route,true,true)
            val mid=adaptiveDisplayPhase369(stopChoice,presented,wifi,lte)
            check(mid==if(accept)s else c)
            val proof=mode(mid,stopChoice.active)==RingMode37.On
            check(proofLossStaticOff119(proof,true,true)==accept)
            val done=adaptiveChoice369(d,d,d,route,true,true)
            val donePhase=adaptiveDisplayPhase369(done,d,d,d)
            check(donePhase==d&&mode(donePhase,done.active)==RingMode37.Off)
            check(proofLossStaticOff119(false,true,true))
            // A newly accepted Start remains the normal connection path.
            check(done.action==AdaptiveAction369.Start)
            check(mode(p,false)==RingMode37.Pending)
            count++
        }
    }
    // Render gate: stale confirmed artwork is suppressed in the same frame
    // as proof loss. Never hide the existing pending-cancel geometry.
    for(actual in RingMode37.entries)for(stage in RippleStage102.entries)
        for(shown in listOf(RippleIndex111.OFF,RippleIndex111.ON,0)){
            val confirmed=stage==RippleStage102.On||stage==RippleStage102.Finishing||stage==RippleStage102.OnBlend
            val expected=actual!=RingMode37.On&&(shown==RippleIndex111.ON||confirmed)
            check(proofLossStaticOff119(actual==RingMode37.On,shown==RippleIndex111.ON,confirmed)==expected)
            if(stage==RippleStage102.Pending&&shown==0)check(!proofLossStaticOff119(actual==RingMode37.On,false,false))
            if(stage==RippleStage102.Returning&&shown==0)check(!proofLossStaticOff119(actual==RingMode37.On,false,false))
            count++
        }
    // Exhaustive original connect/cancel geometry at all 27 branch keys.
    // Forward proof finish and cancel still use the same 27 assets, frame
    // indices, exact original paths and three-page prefetch cap.
    val fin=RippleIndex111.ENTER+RippleIndex111.WAIT
    val end=fin+27*RippleIndex111.FORK
    val err=end+RippleIndex111.TAIL
    for(key in 0..26)for(dt in -6..60){
        val b=(key*RippleIndex111.STEP).toLong();val t=b+dt
        val wait=RippleIndex111.waiting(t)
        val connected=when {
            dt<0->wait
            dt<RippleIndex111.FORK->fin+key*RippleIndex111.FORK+dt
            dt<RippleIndex111.FORK+RippleIndex111.TAIL->end+dt-RippleIndex111.FORK
            else->RippleIndex111.ON
        }
        val cancel=when{
            dt<0->wait
            dt>=RippleIndex111.CANCEL||key==0->RippleIndex111.OFF
            else->err+(key-1)*RippleIndex111.CANCEL+dt
        }
        check(RippleIndex111.position(t,b,true,false)==connected)
        check(RippleIndex111.position(t,b,false,true)==cancel)
        check(RippleIndex111.position(t,b,false,false)==wait)
        for(id in listOf(connected,cancel,wait))if(id>=0){
            check(RippleIndex111.path(id).startsWith("pages/"))
            check(cinematicPath113(RippleIndex111.path(id),true).startsWith("original/pages/"))
            val wanted=cinematicWants113(wait,true,id,null,null,true)
            check(wanted.size<=3&&wanted.all{it.startsWith("original/pages/")})
        }
        count++
    }
    // Accepted Start and quick confirmed Wi-Fi entry still use existing
    // cinematic admission and bounded advancing clock; no Stop intent.
    for(expected in listOf("Start","None"))for(request in listOf(null,"Start","None"))for(age in listOf(-1L,0L,1L,7999L,8000L,8001L)){
        check(cinematicIntent113(expected,request,age)==(expected==request&&age in 0L..8000L))
        count++
    }
    for(ready in listOf(false,true))for(now in listOf(0L,32_999_999L,33_000_000L,66_000_000L)){
        check(cinematicCanAdvance114(ready,now,33_000_000L)==(ready&&now>=33_000_000L))
        count++
    }
    check(cinematicGate114(0)==6L&&CinematicFrameNs114==33_000_000L)
    check(!cinematicMissExpired114(3_999_999_999L,0L)&&cinematicMissExpired114(4_000_000_000L,0L));count++
    // Sprite ownership/physics remain intact. Terminal stop uses the
    // independently animated orb, while pending original assets own it.
    for(off in listOf(false,true))for(original in listOf(false,true))for(fallback in listOf(false,true)){
        check(showIndependentOrb117(off,original,fallback)==(!original&&(off||fallback)));count++
    }
    for(action in listOf(OrbAction111.Stop,OrbAction111.Cancel)){
        check(orbCommand111(action,OrbTouch111.HiddenZone,0f,-85f,85f,200L,5f,false))
        check(!orbCommand111(action,OrbTouch111.HiddenZone,0f,-85f,85f,200L,5f,true));count++
    }
    check(orbCommand111(OrbAction111.Start,OrbTouch111.VisibleOrb,0f,0f,0f,100L,5f,false))
    check(orbOptical111(OrbPoint111(OrbRestX111,OrbRestY111)).opacity==1f)
    check(orbOptical111(OrbPoint111(OrbRestX111,OrbSinkY111)).opacity==0f);count++
    println("OBHODUS119_STATIC_OFF_NO_REVERSE_CONNECT_UNCHANGED_PASS $count")
}
