#include "window_geometry_policy.h"
#include <assert.h>
#include <stdio.h>

static bool equal(HFWindowRect a, HFWindowRect b) {
    return a.x == b.x && a.y == b.y && a.width == b.width && a.height == b.height;
}
static void check(HFWindowRect area, HFWindowRect current, HFWindowPlacement action,
                  bool ok, HFWindowRect expected) {
    HFWindowRect out = {77, 88, 99, 111};
    HFWindowRect sentinel = out;
    assert(HFPlanWindowFrame(area, current, action, &out) == ok);
    assert(equal(out, ok ? expected : sentinel));
}
int main(void) {
    HFWindowRect a = {0, 25, 1441, 850}, w = {20, 30, 600, 400};
    check(a,w,HFWindowLeft,true,(HFWindowRect){0,25,720,850});
    check(a,w,HFWindowRight,true,(HFWindowRect){720,25,721,850});
    check(a,w,HFWindowCenter,true,(HFWindowRect){420.5,250,600,400});
    check(a,w,HFWindowFill,true,a);
    HFWindowRect left = {-1920, -100, 1920, 1000};
    check(left,w,HFWindowLeft,true,(HFWindowRect){-1920,-100,960,1000});
    check(left,w,HFWindowRight,true,(HFWindowRect){-960,-100,960,1000});
    check(left,w,HFWindowCenter,true,(HFWindowRect){-1260,200,600,400});
    HFWindowRect upper = {200,-1100,1000.5,1050};
    check(upper,w,HFWindowRight,true,(HFWindowRect){700,-1100,500.5,1050});
    check(a,a,HFWindowCenter,true,a);
    check(a,(HFWindowRect){0,0,1442,400},HFWindowCenter,false,a);
    check(a,(HFWindowRect){0,0,600,851},HFWindowCenter,false,a);
    check((HFWindowRect){0,0,1.5,50},w,HFWindowLeft,false,a);
    check((HFWindowRect){0,0,0,50},w,HFWindowFill,false,a);
    check((HFWindowRect){0,0,50,-1},w,HFWindowFill,false,a);
    check((HFWindowRect){NAN,0,50,50},w,HFWindowFill,false,a);
    check((HFWindowRect){0,0,INFINITY,50},w,HFWindowFill,false,a);
    check((HFWindowRect){999999,0,50,50},w,HFWindowFill,false,a);
    check(a,(HFWindowRect){0,0,NAN,400},HFWindowLeft,false,a);
    check(a,w,(HFWindowPlacement)99,false,a);
    assert(!HFPlanWindowFrame(a,w,HFWindowFill,NULL));
    puts("PASS 20 deterministic geometry cases");
    /* Sweep integer work-area widths and negative/positive display origins. */
    unsigned count = 0;
    for (int x = -3000; x <= 3000; x += 300) {
        for (int width = 2; width <= 4096; width += 7) {
            HFWindowRect area = {x, -200, width, 900}, l, r;
            assert(HFPlanWindowFrame(area,w,HFWindowLeft,&l));
            assert(HFPlanWindowFrame(area,w,HFWindowRight,&r));
            assert(l.x == area.x && l.x+l.width == r.x);
            assert(r.x+r.width == area.x+area.width);
            assert(l.y == r.y && l.height == r.height);
            ++count;
        }
    }
    printf("PASS %u partition property cases\n", count);
    return 0;
}
