package media.musicflow.remote;

public final class VolumeRequestTest {
    private static void equal(int expected,int actual){if(expected!=actual)throw new AssertionError(expected+" != "+actual);}
    public static void main(String[] args){
        VolumeRequest v=new VolumeRequest();v.adjust(1);v.adjust(1);v.adjust(-1);
        VolumeRequest.Change first=v.take();equal(55,first.resolve(50));equal(75,first.resolve(70));
        v.adjust(1);equal(60,v.take().resolve(55));
        v.set(98);v.adjust(1);equal(100,v.take().resolve(30));
        v.adjust(-1);equal(0,v.take().resolve(2));
        v.set(22);v.adjust(-1);equal(17,v.take().resolve(90));
        if(v.pending())throw new AssertionError("Uncleared pending request");
        System.out.println("PASS hardware volume repeat batching, fresh remote base, in-flight update and bounds");
    }
}
