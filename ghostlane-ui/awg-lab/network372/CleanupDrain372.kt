package org.olcbox.app.vpn.service

/** One process-wide cleanup barrier: HEV and the Rust engine outlive Service instances. */
internal class ProcessCleanupGate372<J:Any> {
    private var owner:Any?=null
    private var signal:J?=null
    @Synchronized fun pending():J?=signal
    @Synchronized fun claim(candidate:Any, barrier:J):Boolean {
        if(signal!=null)return false
        owner=candidate;signal=barrier;return true
    }
    @Synchronized fun owns(candidate:Any, barrier:J):Boolean=owner===candidate&&signal===barrier
    /** Keep publication and barrier retirement serialized against a new pending() reader. */
    @Synchronized fun finish(candidate:Any, barrier:J, publish:()->Unit):Boolean {
        if(!owns(candidate,barrier))return false
        owner=null;signal=null;publish();return true
    }
}

internal object CleanupDrain372 {
    fun ready(startEnded:Boolean, pendingOwnStart:Boolean, interfaceUp:Boolean,
              hevLive:Boolean, nativeStopStillOwed:Boolean, proxyUp:Boolean,
              rtcLive:Boolean, awgLive:Boolean, localWorker:Boolean,
              listenerLive:Boolean):Boolean =
        startEnded && !pendingOwnStart && !interfaceUp && !hevLive && !nativeStopStillOwed &&
            !proxyUp && !rtcLive && !awgLive && !localWorker && !listenerLive
}
