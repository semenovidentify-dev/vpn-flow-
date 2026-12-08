#include "window_restore_policy.h"
#include <assert.h>
#include <stdio.h>

static void check(const int *states, size_t n, int expected, size_t selected) {
    size_t index = 999;
    assert(HFRestoreSelection(states, n, &index) == expected);
    assert(index == (expected == 0 ? selected : 999));
}
int main(void) {
    check(NULL, 0, 4, 0);
    check((int[]){0}, 1, 0, 0);
    check((int[]){1}, 1, 0, 0);
    check((int[]){0,1,0}, 3, 0, 1);
    check((int[]){1,0,0}, 3, 0, 0);
    check((int[]){0,0,1}, 3, 0, 2);
    check((int[]){1,1}, 2, 5, 0);
    check((int[]){0,0}, 2, 5, 0);
    check((int[]){1,-1}, 2, 6, 0);
    check((int[]){-1,0}, 2, 6, 0);
    check((int[]){-1}, 1, 6, 0);
    check((int[]){2}, 1, 6, 0);
    check(NULL, 1, 6, 0);
    int many[HF_RESTORE_MAX_WINDOWS+1] = {0};
    many[HF_RESTORE_MAX_WINDOWS-1] = 1;
    check(many, HF_RESTORE_MAX_WINDOWS, 0, HF_RESTORE_MAX_WINDOWS-1);
    check(many, HF_RESTORE_MAX_WINDOWS+1, 6, 0);
    assert(HFRestoreSelection(many, 1, NULL) == 6);
    puts("PASS 16 restore-selection cases");
    return 0;
}
