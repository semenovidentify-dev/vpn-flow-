#ifndef HF_UI_STRUCTURE_READBACK_H
#define HF_UI_STRUCTURE_READBACK_H
#include <float.h>
#include <math.h>

/* Compare numeric AX values locally. No value is sent to the model.
 * 1 = movement in requested direction, -1 = opposite, 0 = not proven.
 * An accepted action never implies an observed change. */
static inline int HFUIAdjustmentDirection(int action,double before,double after) {
    if((action!=1&&action!=2)||!isfinite(before)||!isfinite(after))return 0;
    double scale=fmax(fabs(before),fabs(after));
    double tolerance=scale*(8.0*DBL_EPSILON);
    double difference=after-before;
    if(!isfinite(difference)||fabs(difference)<=tolerance)return 0;
    return ((action==1&&difference>0)||(action==2&&difference<0))?1:-1;
}
#endif
