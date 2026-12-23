package com.dayprogress.widget;

/** Process-local monotonic cooldown, one in-flight request. Busy requests are dropped, never queued. */
final class RefreshGate {
    private final long cooldownMs;
    private boolean running;
    private boolean attempted;
    private long lastCompleted;
    private long lastRevision;
    RefreshGate(long cooldownMs) { if(cooldownMs < 0) throw new IllegalArgumentException(); this.cooldownMs=cooldownMs; }
    synchronized boolean tryStart(long now, long revision) {
        if(running) return false;
        if(attempted && revision==lastRevision && now>=lastCompleted && now-lastCompleted<cooldownMs) return false;
        running=true;
        return true;
    }
    synchronized void finish(long now,long revision) {
        attempted=true;lastCompleted=now;lastRevision=revision;running=false;
    }
}
