package org.olcbox.app.ui.features.home

/** Optional host-only tests, not executed or compiled on user hold. */
fun main(){
    val O=RingMode37.Off;val P=RingMode37.Pending;val N=RingMode37.On
    for(p in RingPhase37.entries){
        check(ringMode37(p,true,true)==O)
        check(ringMode37(p,false,false)!=N)
    }
    check(ringMode37(RingPhase37.Connected,false,true)==N)
    check(ringMode37(RingPhase37.Connecting,false,false)==P)
    check(ringMode37(RingPhase37.Reconnecting,false,true)==P)
    check(ringObserve37(RingObservation37(N,360f),P,false).angle==0f)
    check(ringObserve37(RingObservation37(P,121.5f),P,false).angle==121.5f)
    check(ringObserve37(RingObservation37(P,215f),P,true).angle==270f)
    check(ringDrawAngle37(P,RingObservation37(N,360f))==0f)
    check(ringDrawAngle37(P,RingObservation37(P,999f))==270f)
    check(ringDrawAngle37(O,RingObservation37(N,360f))==0f)
    check(ringDrawAngle37(N,RingObservation37(P,70f))==70f)
    check(ringObserve37(RingObservation37(P,270f),N,false).angle==270f)
    check(ringObserve37(RingObservation37(P,270f),N,false,false).angle==360f)
    check(ringDrawAngle37(N,RingObservation37(N,360f))==360f)
    check(!ringMayFinish37(P,true,false,270f)&&ringMayFinish37(N,true,false,270f))
    check(!ringMayAnimate37(P,false,false)&&!ringMayAnimate37(P,true,true))
    check(ringMayAnimate37(P,true,false)&&!ringMayAnimate37(N,true,false))
    println("RING_SWEEP_37_TRUTH_VISIBILITY_POLICY_PASS")
}
