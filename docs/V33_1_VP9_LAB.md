# VPN Flow V33.1 VP9 Lab — independent candidate

Branch owner: ordinary ChatGPT audit; **not V34 Work**. Base is the installed V33 commit 54ad195c2d8f1c591169920dd5eab9e6d5f5b07e. Do not merge this branch or start an Android build until reviewed. Work should continue from its own V33/V34 branch; no cherry-pick is required.

Scope: one allocation-only change in the pinned Rust VP9 payloader: allocate each fragment once and reserve the exact count of output fragments. Existing V33 patches, protocol bytes, frame sizes, queue policy, timing, configuration and server stay unchanged. The test compares byte output and picture ID state with the old implementation across MTUs and boundary lengths. This does not establish improved battery life or throughput. CI host tests only; no APK or production changes. If useful, cherry-pick the isolated patch after independent review and device A/B. The pending-backlog and runtime investigations remain separate and are not implemented here.
