# 308 selection gate after successful 307 CI
2026-12-09; 307 run 48288327378, job 148248834354, commit fa16c640e7f2094d4aa703753fa7749175117a95: success. All required 307 test markers present; APK artifact 16278215009, SHA256 6193a2879efd4c25bf6238b7a2996ee7fbaabd014d4472f9f34d557db2c1b5be. 305 and 306 reference artifacts remain unchanged.

## Actual CI measurements
Three repeats per worker count and workload; 80 short connections each with four bulk flows; values are medians across the three runs, host loopback only. These are not measurements of Pixel, MTS Link, radio, or battery.

| Mode | Workers | Connect p95 us | First-response p95 us | First-response p99 us | Worker busy ms | Parks | Bulk bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| paced | 2 | 233 | 346 | 380 | 10.124 | 185 | 1048576 |
| paced | 3 | 166 | 268 | 279 | 12.054 | 235 | 1048576 |
| paced | 4 | 164 | 283 | 309 | 13.453 | 304 | 1048576 |
| paced | 6 | 213 | 320 | 416 | 14.221 | 273 | 1048576 |
| saturated | 2 | 170 | 386 | 442 | 571.894 | 39831 | 1044447232 |
| saturated | 3 | 154 | 308 | 341 | 763.217 | 52428 | 1134657536 |
| saturated | 4 | 155 | 294 | 395 | 909.653 | 62258 | 1210482688 |
| saturated | 6 | 375 | 629 | 688 | 425.662 | 15328 | 726401024 |

Paced: 3 vs 2 has 22.5% lower first-response p95, 26.6% lower p99, 19.1% more worker busy time with identical bulk bytes, 27.0% more parks. Saturated: 20.2% lower p95, 22.9% lower p99, 8.6% more useful bulk bytes, but 22.8% higher median busy ns/MiB (705315 vs 574155; median of per-run ratios). Parks are not modem wakeups. Do not select higher worker counts for peak throughput; 3 is the responsiveness candidate, 2 the lower CPU-work reference. Do not infer measured energy or temperature. Retain 307 profile until owner A/B feedback; if hotter, isolate worker count with all other 307 overlays held fixed rather than attributing all changes to Tokio.

## 308 selection
- 3528 single-packet VP9 borrowed frame path is the primary staged candidate for short requests, conditional on full VP8, MTS readers and loss/reorder equivalence tests; no native execution yet.
- 3527 exact RTP capacity accounting stays deferred until native representative loss workload or actual trace supports it. Clean or short queues may regress.
- Audit of SMUX driver.rs:135-232 and 309-374: reads buffered frames under shared lock then polls transport until pending; outer driver reads before writes and repeats until no progress. Sustained ready input could increase per-poll work and delay short streams/updates. This is a plausible scheduling issue, not established defect. No arbitrary yield or frame budget yet: must preserve EOF, error, token-bucket, update/FIN ordering, keepalive and wake registration. Test mixed real SMUX streams over a bounded transport, not just TCP echo; instrument per-poll frame counts/lock hold and p95/p99 short stream progress under bulk load. Existing 3515 bounded ReadBuf initialization remains deferred: main pooled copy buffers already initialized, extra front length lookup can add work; test both initialized/uninitialized callers before reconsidering.
- No changes to server, protocol, timers, GPU, radio or security. No 308 workflow/request modification, no compilation. Device A/B with matched resolution/brightness, network type, starting thermal state and useful workload required for selecting runtime and further optimization. 305 thermal baseline, 306 responsiveness baseline, 307 mixed candidate.

## Owner field feedback and 308 direction
Owner now reports 307 subjectively more stable but definitely hotter than 305. Operator conditions remain uncontrolled. Highest priority thermal/energy, then stability. The 307 native code and 306 improvements should not be wholesale reverted. 3530 stages only the reversal of Android worker count 3 -> 2 after 3524, leaves all other 307 overlays and host runtime test matrix unchanged. Both exact inverse anchors verified after reconstructing the two prior 358 and 3524 runtime anchors. Choose 2 as energy-first provisional candidate; retain 3 as separate comparison, not dynamically switch the process-wide runtime. 305 and 306 APKs stay unchanged. No claim 2 workers alone will reproduce 305 temperatures: 306 already had 2 and may be hotter. 3528/3529 target short requests independently; 3527 remains deferred.

### 3531 SMUX bounded warm pool — experimental
Audit driver.rs:295–299, state.rs:889–893, arena.rs:52–102. After each finished write with empty send order and no queued RX/TX bytes, trim_pool releases all pooled 4 KiB chunks if none in use. Bursty request/response traffic may repeatedly allocate and zero them. Existing allocator reuses chunks while nonempty but this boundary can defeat reuse. Staged an alternate small warm pool: keep at most two free chunks (8 KiB) per live session at the existing trim boundary, never exceed configured retain cap; explicit release_pool unchanged; last stream handle drop releases if arena empty; original driver trim still releases all when no handles or closed. Queue bytes, order, flow control, protocol, window and timers untouched. Source anchors verified, not native execution. A memory retention tradeoff: idle live stream may retain 8 KiB; not a claim of lower memory or energy. A simple ideal single-chunk burst model would avoid repeat allocations, but actual churn rate unknown. New arena test verifies 0/1/2/16-chunk caps, payload equality, reuse and explicit trim. Before selecting: run full SMUX suite including memory-budget and close/error/half-close tests, add integrated stream lifecycle/idle tests, measure allocator counts and equal-work CPU in mixed SMUX request/bulk workloads; reject if memory/latency regress or benefit negligible. Do not enable by default without evidence. The driver read-before-write scheduling issue remains an audit hypothesis, not patched blindly.

308 source-only, no changes to workflow, build request, APK or stable branch; no compilation until explicit approval. Current selected candidate order: 3530 energy-first profile, 3528 borrowed single VP9 frame and 3529 owned DNS frame conditional on tests; keep 3527 and 3531 separate pending measurements.
