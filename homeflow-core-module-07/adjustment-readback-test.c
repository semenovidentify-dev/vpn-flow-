#include "ui_structure_readback.h"
#include <assert.h>
#include <stdio.h>
int main(void){
    assert(HFUIAdjustmentDirection(1,1,2)==1);
    assert(HFUIAdjustmentDirection(2,2,1)==1);
    assert(HFUIAdjustmentDirection(1,2,1)==-1);
    assert(HFUIAdjustmentDirection(2,1,2)==-1);
    assert(HFUIAdjustmentDirection(1,0,0)==0);
    assert(HFUIAdjustmentDirection(2,1,nextafter(1.0,0.0))==0);
    assert(HFUIAdjustmentDirection(1,-2,-1)==1);
    assert(HFUIAdjustmentDirection(1,-1,1)==1);
    assert(HFUIAdjustmentDirection(2,0,-0.01)==1);
    assert(HFUIAdjustmentDirection(1,1e-200,2e-200)==1);
    assert(HFUIAdjustmentDirection(1,NAN,1)==0);
    assert(HFUIAdjustmentDirection(1,1,INFINITY)==0);
    assert(HFUIAdjustmentDirection(1,-DBL_MAX,DBL_MAX)==0);
    assert(HFUIAdjustmentDirection(0,1,2)==0);
    assert(HFUIAdjustmentDirection(3,1,2)==0);
    puts("PASS 15 numeric adjustment readback cases");
    return 0;
}
