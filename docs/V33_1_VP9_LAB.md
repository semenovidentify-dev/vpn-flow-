# VPN Flow V33.1 VP9 Lab — independent candidate

Branch owner: ordinary ChatGPT audit; **not V34 Work**. Base is the installed V33 commit 54ad195c2d8f1c591169920dd5eab9e6d5f5b07e. Do not merge this branch or start an Android build until reviewed. Work should continue from its own V33/V34 branch; no cherry-pick is required.

Scope: one allocation-only change in the pinned Rust VP9 payloader: allocate each fragment once and reserve the exact count of output fragments. Existing V33 patches, protocol bytes, frame sizes, queue policy, timing, configuration and server stay unchanged. The test compares byte output and picture ID state with the old implementation across MTUs and boundary lengths. This does not establish improved battery life or throughput. CI host tests only; no APK or production changes. If useful, cherry-pick the isolated patch after independent review and device A/B. The pending-backlog and runtime investigations remain separate and are not implemented here.

## Host allocation evidence

First host run 47875438680: 59 unit tests and 9 integration tests passed. Follow-up CI measures allocator calls for 512 samples at each of five sizes using the same Rust release profile and a thread-local counter. Both builds retain V33 fixes. Counts are System allocator API calls, not physical copies, resident memory, CPU time, or phone energy. The measurement harness is never shipped. The comparator refuses missing rows, unequal fragment counts, or an increase in allocation/reallocation calls. V34 independently includes the per-fragment reservation change; assess only the residual list reservation change before any future cherry-pick.

## Heat investigation

The installed V33 vs V32 source delta is restricted to VP8 epoch cleanup/frame size, HEV mapped IPv4 UDP reply, and build/test scripts. No new steady-state Android polling or runtime worker policy found in that delta. More successfully returned UDP traffic, repeated network work, radio conditions and measurement load are hypotheses, not established causes. Compare equal completed work, idle screen-off, Wi-Fi and LTE separately. Preserve V34 as a separate branch and do not infer thermal improvements from host allocations.

## Measured result (CI 47877499893, release host build)

| Sample bytes | Fragments | V33 allocation + reallocation calls | Lab calls | V33 requested bytes | Lab requested bytes |
|---:|---:|---:|---:|---:|---:|
|80|1|3|2|120|112|
|1400|2|5|3|1470|1459|
|4096|4|9|5|4226|4209|
|16384|14|29|15|16814|16767|
|61440|52|105|53|63010|62849|

All 512 iterations per size, zero realloc calls for Lab, unchanged fragment counts. 59 unit + 9 integration + 1 allocation test passed. https://github.com/semenovidentify-dev/vpn-flow-/actions/runs/47877499893 . This is only the VP9 payloader, not total runtime allocation or physical Pixel energy. V34 already independently includes per-fragment reservation; do not claim these gains again on top of V34. The residual exact outer-list reservation did not reduce observed allocation counts for these sizes; no need to merge it on this evidence alone. Preserve V34 as a separate branch.

## Receive-side candidate (independent, not in V34)

When a duplicate RTP packet arrives while a gap holds the original, the pinned reader obtains another buffer and replaces the old packet. The isolated candidate reuses the already-held normal-size buffer if it fits, preserving the latest-copy rule, marker, payload type, gap age handling, window and fallback for larger buffers. Two regression tests assert actual pointer reuse with no free buffer and verify fallback/expiry. No wire/timing/config changes. This can only save allocation work on matching duplicates; common in-order traffic and device heat remain unmeasured. Do not merge before CI and review.
