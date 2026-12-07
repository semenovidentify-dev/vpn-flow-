# Library 25 — partial source preservation and audit, 2026-12-07

This directory contains two exact source files from the supplied Codex archive, not a complete installable release. No other branch was modified. Do not deploy it.

## Verified
- Supplied ZIP SHA-256: 611bc4e2480c26c89fdc8d6ea5442358ccc4226484cf412d85ac7a8e9a0d145e
- UI SHA-256: 260985423122e673a03d34b417c1c155312d110f966c79c4e07c82ea4f7e4b38. Rebuilding via build.py reproduced it.
- node --test regression.cjs: 126/126 pass in the Linux VM fixture.
- test_install.py: filesystem transaction checks pass for both L23 and L24 base files.
- 13/15 extension manifest files present and hash-verified; ONNX and WASM were deliberately omitted from the audit ZIP.
- Legacy test.cjs fails at window.addEventListener in its VM; it also requires the owner's separate voice catalog, which was not supplied. Catalog/audio checks not rerun.
- Uploaded source files pcm-engine.js and semantic-core.mjs have exact matching git blob IDs: 17f8d83a56a579df1449a00df05b3f6e4a27de5f and fa661be80af1a8778bf06417476261c5e45f690c.

## Priorities for follow-up
1. Gemini audio clicks: pcm-engine.js cancels future gain automation on each incoming chunk; gap handling can cancel a previous burst's fade-out. Also the 30 ms per-arrival lead can cause underruns. Existing VM AudioParam doubles do not implement setValueAtTime, so the real envelope is not exercised. Reproduce with OfflineAudioContext and controlled packet gaps/late arrivals, then actual Chrome. Compare pcm_gap, pcm_edge and first audible onset logs. Preserve original WAVs. Do not claim cause proven by source review.
2. Latency: 125 ms classification debounce, >=120 ms STT settlement, 150 ms request timeout and up to 650 ms PCM pre-roll are different potentially overlapping windows. Measure each stage; do not sum them blindly or lower safeguards globally.
3. Semantic coverage: deployed rank uses prototype embeddings and margin, not the separate semantic-head.json. farewell, recovery, interest and work_done thresholds score=1/margin=1 effectively disable those model classes. Improve representative positive/negative data and recalibrate on development data; reserve a fresh blind final set. Do not route device actions from classification alone.
4. New clips need metadata mapping/eligibility checks; search_start currently has a restrictive wording check. Confirm actual catalog coverage and dedup before paid generation.
5. Extension availability: ping checks messaging but not model readiness; worker/model reload and timeout recovery need explicit tests. Keep origin, host signature, audio catalog and rollback unchanged.

This is a public repository. No personal speech logs, credentials, actual voice WAVs, or model/runtime binaries have been committed. Complete archive upload remains outstanding; check privacy and third-party licenses before publishing. No live Mac or WebAudio test was performed during this audit.
