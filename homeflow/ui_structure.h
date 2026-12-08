#ifndef HF_UI_STRUCTURE_H
#define HF_UI_STRUCTURE_H
#include <stdint.h>
#define HF_UI_ROLE_COUNT 9
#define HF_UI_MAX_NODES 96
#define HF_UI_ROLE_BYTES 64
#define HF_UI_ACTION_COUNT 7
#define HF_UI_LABEL_BYTES 385
typedef struct {
    int parent;
    int category;
    char role[HF_UI_ROLE_BYTES];
    uint32_t actions;
    int actions_known;
    int enabled; /* 0 unknown, 1 disabled, 2 enabled */
    char label[HF_UI_LABEL_BYTES];
} HFUINode;
typedef struct {
    int roles[HF_UI_ROLE_COUNT];
    int visited;
    int partial;
    int budget_limited;
    HFUINode nodes[HF_UI_MAX_NODES];
} HFUIStructure;
/* Read-only snapshot. Only bounded control labels; no field values, document or window titles, URLs or coordinates. */
/* Internal retained references, never serialized or returned to the model.
 * Caller supplies a zero-initialized table and releases it exactly once. */
typedef struct { uintptr_t items[HF_UI_MAX_NODES]; } HFUIRefs;
int homeflow_ui_structure_bound(int pid, uintptr_t handle, uintptr_t expected, HFUIStructure *out, HFUIRefs *refs);
void homeflow_ui_refs_release(HFUIRefs *refs);
int homeflow_ui_refs_same(const HFUIRefs *a, const HFUIRefs *b, int index);
/* Retained, process-local AX reference; only synchronous scene callers use it. */
uintptr_t homeflow_ui_window_hold(int pid);
int homeflow_ui_window_matches(int pid, uintptr_t window);
void homeflow_ui_window_release(uintptr_t window);
/* Local confirmation metadata and one explicitly approved press. */
int homeflow_ui_window_title(int pid, uintptr_t window, char *out, int capacity);
int homeflow_ui_refs_action(int pid, uintptr_t handle, uintptr_t window,
    const HFUIRefs *original, const HFUIRefs *latest, int index,
    const char *role, const char *label, const char *window_title, int action);
#endif
