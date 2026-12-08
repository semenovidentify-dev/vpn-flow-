#ifndef HF_WINDOW_GEOMETRY_POLICY_H
#define HF_WINDOW_GEOMETRY_POLICY_H

#include <math.h>
#include <stdbool.h>

/* All rectangles must already use the same top-left AX coordinate space.
 * The caller must select a unique display and supply its visible work area,
 * excluding the Dock and menu bar. This planner never moves a window. */
typedef struct { double x, y, width, height; } HFWindowRect;
typedef enum {
    HFWindowLeft = 0, HFWindowRight = 1,
    HFWindowCenter = 2, HFWindowFill = 3
} HFWindowPlacement;

static inline bool HFWindowRectValid(HFWindowRect r) {
    const double limit = 1000000.0;
    return isfinite(r.x) && isfinite(r.y) && isfinite(r.width) && isfinite(r.height) &&
           fabs(r.x) <= limit && fabs(r.y) <= limit &&
           r.width >= 1.0 && r.height >= 1.0 && r.width <= limit && r.height <= limit &&
           fabs(r.x + r.width) <= limit && fabs(r.y + r.height) <= limit;
}

/* On failure leave *out untouched. Center preserves the current size;
 * it refuses oversized windows instead of silently resizing them.
 * Left/right partition the work area, including odd widths, without overlap. */
static inline bool HFPlanWindowFrame(HFWindowRect area, HFWindowRect current,
                                     HFWindowPlacement placement, HFWindowRect *out) {
    if (!out || !HFWindowRectValid(area) || !HFWindowRectValid(current)) return false;
    HFWindowRect result = area;
    switch (placement) {
        case HFWindowLeft:
        case HFWindowRight: {
            double half = floor(area.width / 2.0);
            if (half < 1.0 || area.width - half < 1.0) return false;
            if (placement == HFWindowLeft) result.width = half;
            else { result.x += half; result.width -= half; }
            break;
        }
        case HFWindowCenter:
            if (current.width > area.width || current.height > area.height) return false;
            result.width = current.width;
            result.height = current.height;
            result.x += (area.width - current.width) / 2.0;
            result.y += (area.height - current.height) / 2.0;
            break;
        case HFWindowFill:
            break;
        default:
            return false;
    }
    if (!HFWindowRectValid(result)) return false;
    *out = result;
    return true;
}
#endif
