# VPN Flow V33.1 VP9 Lab — independent candidate

Branch owner: ordinary ChatGPT audit; **not V34 Work**. Base is the installed V33 commit 54ad195c2d8f1c591169920dd5eab9e6d5f5b07e. Do not merge this branch or start an Android build until reviewed. Work should continue from its own V33/V34 branch; no cherry-pick is required.

Scope: one allocation-only change in the pinned Rust VP9 payloader: allocate each fragment once and reserve the exact count of output fragments. Existing V33 patches, protocol bytes, frame sizes, queue policy, timing, configuration and server stay unchanged. The test compares byte output and picture ID state with the old implementation across MTUs and boundary lengths. This does not establish improved battery life or throughput. CI host tests only; no APK or production changes. If useful, cherry-pick the isolated patch after independent review and device A/B. The pending-backlog and runtime investigations remain separate and are not implemented here.

## Host allocation evidence

First host run 47875438680: 59 unit tests and 9 integration tests passed. Follow-up CI measures allocator calls for 512 samples at each of five sizes using the same Rust release profile and a thread-local counter. Both builds retain V33 fixes. Counts are System allocator API calls, not physical copies, resident memory, CPU time, or phone energy. The measurement harness is never shipped. The comparator refuses missing rows, unequal fragment counts, or an increase in allocation/reallocation calls. V34 independently includes the per-fragment reservation change; assess only the residual list reservation change before any future cherry-pick.

## Heat investigation

The installed V33 vs V32 source delta is restricted to VP8 epoch cleanup/frame size, HEV mapped IPv4 UDP reply, and build/test scripts. No new steady-state Android polling or runtime worker policy found in that delta. More successfully returned UDP traffic, repeated network work, radio conditions and measurement load are hypotheses, not established causes. Compare equal completed work, idle screen-off, Wi-Fi and LTE separately. Preserve V34 as a separate branch and do not infer thermal improvements from host allocations.
