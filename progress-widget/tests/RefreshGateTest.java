package com.dayprogress.widget;

/** Plain JVM regression: no Android, no live site. Run with javac + java -ea. */
public final class RefreshGateTest {
    private static void check(boolean v){if(!v)throw new AssertionError("refresh gate regression");}
    public static void main(String[] args){
        RefreshGate g=new RefreshGate(15000);
        check(g.tryStart(1000,0));
        for(int i=0;i<50;i++)check(!g.tryStart(1001+i,0));
        check(!g.tryStart(2000,1)); // no concurrent fetch across config change
        g.finish(3000,0);
        check(!g.tryStart(17999,0));
        check(g.tryStart(18000,0));
        g.finish(18100,0);
        check(g.tryStart(18101,1)); // deliberate new config may fetch immediately
        g.finish(19000,1);
        check(!g.tryStart(19001,1));
        check(g.tryStart(34000,1));
        g.finish(35000,1);
        check(g.tryStart(35000+1800000,1)); // existing periodic update still allowed
        System.out.println("RefreshGateTest PASS");
    }
}
