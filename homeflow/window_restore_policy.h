#ifndef HF_WINDOW_RESTORE_POLICY_H
#define HF_WINDOW_RESTORE_POLICY_H
#include <stddef.h>

#define HF_RESTORE_MAX_WINDOWS 16

/* State: -1 unknown, 0 not minimized, 1 minimized.
 * Return codes match the native window bridge. Never select on partial data.
 * An already-visible result is valid only for a sole window. */
static inline int HFRestoreSelection(const int *states, size_t count, size_t *index) {
    if (!index) return 6;
    if (count == 0) return 4;
    if (!states || count > HF_RESTORE_MAX_WINDOWS) return 6;
    size_t candidate = 0, minimized = 0;
    for (size_t i = 0; i < count; ++i) {
        if (states[i] != 0 && states[i] != 1) return 6;
        if (states[i] == 1) { candidate = i; ++minimized; }
    }
    if (minimized == 1) { *index = candidate; return 0; }
    if (count == 1 && minimized == 0) { *index = 0; return 0; }
    return 5;
}
#endif
