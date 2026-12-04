package media.musicflow.remote;

/** Coalesces key repeats; a new request is not overwritten by an older acknowledgement. */
final class VolumeRequest {
    static final class Change {
        final Integer absolute; final int delta;
        Change(Integer absolute,int delta){this.absolute=absolute;this.delta=delta;}
        int resolve(int current){return absolute!=null?absolute:clamp(current+delta);}
    }
    private Integer absolute;
    private int delta;
    void adjust(int direction){
        int step=Integer.signum(direction)*5;
        if(absolute!=null)absolute=clamp(absolute+step);else delta=Math.max(-100,Math.min(100,delta+step));
    }
    void set(int value){absolute=clamp(value);delta=0;}
    boolean pending(){return absolute!=null||delta!=0;}
    Change take(){Change result=new Change(absolute,delta);clear();return result;}
    void clear(){absolute=null;delta=0;}
    static int clamp(int value){return Math.max(0,Math.min(100,value));}
}
