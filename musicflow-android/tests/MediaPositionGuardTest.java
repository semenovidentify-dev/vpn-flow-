package media.musicflow.remote;
final class MediaPositionGuardTest {
    private static void eq(long a,long b){if(a!=b)throw new AssertionError(a+" != "+b);}
    public static void main(String[] args){
        MediaPositionGuard g=new MediaPositionGuard();
        eq(g.accept("a",240000,239000,true,false,1000),239000);
        eq(g.accept("b",180000,180000,true,false,1100),-1);
        if(!g.startedHold())throw new AssertionError("missing settle signal");
        eq(g.accept("b",180000,180000,true,false,1450),-1);
        eq(g.accept("b",180000,550,true,false,1900),550);
        eq(g.accept("b",180000,179500,true,true,2000),179500);
        eq(g.accept("c",150000,150000,true,false,2100),-1);
        eq(g.accept("c",150000,150000,true,false,4700),150000);
        eq(g.accept("d",130000,0,true,false,4800),0);
        eq(g.accept("d",130000,0,false,false,4900),0);
        g.reset();eq(g.accept("e",120000,119500,true,false,5000),119500);
        eq(g.accept("f",100000,100000,true,true,5100),100000);
        System.out.println("MediaPositionGuard tests passed (10 samples plus settle signal)");
    }
}
