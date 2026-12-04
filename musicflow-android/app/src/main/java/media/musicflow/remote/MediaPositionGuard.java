package media.musicflow.remote;

/** A track change may arrive before the browser updates its progress. Never publish
 * a guessed start/end; briefly report unknown when a new track inherits the old end. */
final class MediaPositionGuard {
    private String track="";
    private long position=-1,until;
    private boolean startedHold;
    long accept(String identity,long duration,long sample,boolean playing,boolean explicitSeek,long now){
        startedHold=false;
        if(identity.isEmpty()){reset();return sample;}
        boolean changed=!track.isEmpty()&&!identity.equals(track);
        boolean nearEnd=duration>1000&&sample>=duration-1000;
        if(explicitSeek)until=0;
        else if(changed){
            until=0;
            if(playing&&nearEnd&&position>=duration-1000){until=now+2500;startedHold=true;}
        }
        track=identity;
        if(until>now&&playing&&nearEnd&&!explicitSeek)return -1;
        if(sample>=0||!playing||now>=until)until=0;
        position=sample;
        return sample;
    }
    boolean startedHold(){return startedHold;}
    void reset(){track="";position=-1;until=0;startedHold=false;}
}
