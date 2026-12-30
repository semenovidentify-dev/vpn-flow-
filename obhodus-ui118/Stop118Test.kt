package org.olcbox.app.ui.features.home

fun main() {
    var n=0
    // Actual adaptive choice and service presentation used by both LTE and Wi-Fi.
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
    for(route in listOf(AdaptiveRoute369.Wifi,AdaptiveRoute369.Lte)) {
        val wifi=if(route==AdaptiveRoute369.Wifi)c else d
        val lte=if(route==AdaptiveRoute369.Lte)c else d
        val choice=adaptiveChoice369(wifi,lte,c,route,true,true)
        check(choice.active&&choice.action==AdaptiveAction369.Stop)
        val connected=adaptiveDisplayPhase369(choice,c,wifi,lte)
        check(mode(connected,choice.active)==RingMode37.On)
        for(accept in listOf(false,true)) {
            var accepted=false;var revision=0L
            check(visualDispatch114({accept}){accepted=true;revision++}==accept)
            check(accepted==accept)
            check(!stopMayRun118(false,true,false,accepted))
            check(stopEffectKey118(false,revision)==0L) // old proof On must not restart
            val stopPresentation=stopPresentation102(accept,c,wifi,lte)
            val stopChoice=adaptiveChoice369(wifi,lte,stopPresentation,route,true,true)
            val mid=adaptiveDisplayPhase369(stopChoice,stopPresentation,wifi,lte)
            val midMode=mode(mid,stopChoice.active)
            check(midMode==if(accept)RingMode37.Off else RingMode37.On)
            check(mid==if(accept)s else c)
            check(stopMayRun118(midMode==RingMode37.Off,true,false,accepted)==accept)
            // Terminal state is another service publication, not a second CTA.
            val done=adaptiveChoice369(d,d,d,route,true,true)
            val doneMode=mode(adaptiveDisplayPhase369(done,d,d,d),done.active)
            check(doneMode==RingMode37.Off)
            if(accept)check(stopEffectKey118(midMode==RingMode37.Off,revision)==stopEffectKey118(doneMode==RingMode37.Off,revision))
            accepted=false
            check(!stopMayRun118(true,true,false,accepted))
            check(mode(p,false)==RingMode37.Pending && stopEffectKey118(false,revision)==0L)
            n++
        }
    }
    for(off in listOf(false,true))for(visible in listOf(false,true))for(reduced in listOf(false,true))for(accepted in listOf(false,true)){
        check(stopMayRun118(off,visible,reduced,accepted)==(off&&visible&&!reduced&&accepted));n++
    }
    val canonical=RippleIndex111.stopFrames118(RippleIndex111.ON,26)
    check(canonical.size==42 && canonical==(0L..41L).map(RippleIndex111::returnOff))
    check(RippleIndex111.path(canonical.first())=="pages/tail-005.webp")
    check(RippleIndex111.path(canonical.last())=="pages/finish-000-000.webp")
    check(StopFirstFrame118==canonical.first());n++
    // Every possible displayed frame (including a fast stop before completion)
    // is the first frame of the reverse/cancel continuation, not a reset.
    fun matrix(shown:Int,key:Int){
        val frames=RippleIndex111.stopFrames118(shown,key)
        check(frames.isNotEmpty()&&frames.size<=54&&frames.all{it in 0 until RippleIndex111.COUNT})
        if(shown>=0)check(frames.first()==shown)
        if(shown==RippleIndex111.ON)check(frames==canonical)
        for(i in frames.indices){
            val current=frames[i];val next=stopNextPage118(frames,i)
            check(next==frames.drop(i+1).firstOrNull{RippleIndex111.path(it)!=RippleIndex111.path(current)})
            val held=frames.getOrElse(i-1){RippleIndex111.ON}
            val pageWant=cinematicWants113(held,true,current,next,null,true)
            check(pageWant.size<=3)
            check(pageWant.all{it.startsWith("original/pages/")})
            check(cinematicPath113(RippleIndex111.path(current),true) in pageWant)
            if(next!=null)check(cinematicPath113(RippleIndex111.path(next),true) in pageWant)
        }
        n++
    }
    for(shown in listOf(RippleIndex111.ON,RippleIndex111.OFF)+(0 until RippleIndex111.COUNT))matrix(shown,0)
    // Every branch key with a tail frame must resume that exact finish branch.
    for(key in 0..26)for(tail in 0 until RippleIndex111.TAIL){
        val displayed=RippleIndex111.position((RippleIndex111.FORK+tail).toLong(),0L,true,false)
        matrix(displayed,key)
        val sequence=RippleIndex111.stopFrames118(displayed,key)
        val expectedFirstFinish=RippleIndex111.position((key*RippleIndex111.STEP+RippleIndex111.FORK-1).toLong(),(key*RippleIndex111.STEP).toLong(),true,false)
        check(sequence[tail+1]==expectedFirstFinish)
    }
    for(speed in listOf(.1f,.25f,.5f,1f,2f,3f,4f)){
        val dwell=stopFrameNs118(speed)
        check(dwell in 8_250_000L..99_000_000L)
        check(stopDeadlineNs118(42,speed)>dwell*42)
        check(StopPageWaitNs118<stopDeadlineNs118(42,speed));n++
    }
    check(stopFrameNs118(1f)*42==1_386_000_000L);n++
    // Handoff cannot show two spheres. Warm/cold ownership and completed
    // stopping are independent of proof, which is always in the Canvas gate.
    for(m in StopOrbMode118.entries)for(original in listOf(false,true))for(image in listOf(false,true)){
        val prep=stopPrepareHiddenOrb118(m,original,image)
        check(prep==(m==StopOrbMode118.SettledBaked||m==StopOrbMode118.Baked&&original&&image))
        check(stopRestoreOrb118(m,prep)==(prep||m==StopOrbMode118.Procedural||m==StopOrbMode118.Settled))
        check(stopFallbackMode118(original,image)==if(original&&image)StopOrbMode118.Baked else StopOrbMode118.Procedural)
        check(stopSettledMode118(m,original,image)==if(m==StopOrbMode118.Baked&&original&&image)StopOrbMode118.SettledBaked else StopOrbMode118.Settled)
        check(stopNeutral118(m)==(m!=StopOrbMode118.None));n++
    }
    for(request in listOf(false,true))for(applied in listOf(false,true)){check(stopSnapRest118(request,applied)==(request&&!applied));n++}
    println("OBHODUS118_ACTUAL_CTA_VISIBLE_REVERSE_AND_HANDOFF_PASS $n")
}
