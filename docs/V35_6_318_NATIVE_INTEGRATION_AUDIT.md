# 318 native integration audit (source-only)

Parent 811c116708cfa26699f891f484c7c3759ccf022a; native pin b51b37cbe3cb19332cae0e3a7e1c57b81fa19546. Latest Android build at review time: 317, run 48655680459 success; no active run among last five. Build request remains 317 / native batch 315.

## Targeted replay executed

Read actual pinned channel.rs, writer.rs and wire.rs and the real overlay scripts at parent. In a separate in-memory JavaScript replay, matched each old fragment exactly once and applied the relevant textual replacements in order: vp8-mtslink-stability.patch (10 hunks), 353 (2), 3519 (10), 3589 (8), 3592 (1), 3588 (16, 250 ms substitution), 3593 (18). Total 65 preceding replacements. Then 3611 (3) and 3612 (4) both succeeded; final changed file scope channel.rs/writer.rs/wire.rs. No residual split_datagram_batch_payload reference in channel.rs; one call to idle_skip_ticks_known_quiet. The replay did not apply appended test modules, all other overlays, or compile Rust. It establishes local anchor compatibility, not complete generated-tree or runtime correctness.

## New opt-in preflight

preflight_318_native.py accepts explicit candidate selections only; rejects wrong pin, missing adaptive base, conflicting or already-applied overlay, scope drift, missing/duplicate test declarations, and git diff --check failures. Manifest hashes selection, gate, 315 scripts and candidate scripts; retain the existing full upstream/native cache identity checks as well. Use only a disposable fully prepared native tree, discard on failure. Not wired to CI.

Examples from ghostlane-ui:
  python preflight_318_native.py --candidate 3612 --manifest
  python preflight_318_native.py --candidate 3611 --candidate 3612 /path/to/disposable-315-tree
  python -m unittest -v test_preflight_318_native

Local Python syntax compile and 7 unittest fixture tests passed (mocked overlay subprocess, real temporary Git repos). Verified fixture behavior: wrong pin, missing base, conflict, correct scope/repeat, extra file, missing test, whitespace. This is a gate test, not a Rust regression run. Local tested source Git blob hashes: 8f3669e265c1dd8a70d26f30354a85a225b84ba6 and 729a995202b162c6c5a82807eb3fd673d5ab4a9b.

## Build decision

No 318 APK build yet: Rust toolchain unavailable in this execution environment; actual overlay application to complete effective tree and native tests, cache/version integration, and candidate selection still needed. Do not select 3611 solely from allocation-count model or 3612 solely from clock-count model. Compare with 317 at equal useful bytes, keep 305 thermal reference. No new runtime change in this audit, no temperature/battery claim. No workflow/build request modification.
