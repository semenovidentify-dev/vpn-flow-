# 3600 — same-generation RTC attempt ownership (isolated candidate)
10 December 2026; base 463f357a97bcb25002afa5d4d8f864ea8f2a505f. 316 CI 48570046778 success, no active runs in latest branch list. 3599 remains unchanged; do not integrate both gates.

## Source evidence
Generated source literals in ghostlane-ui/apply_polish.py:334,342,347, before subsequent overlays:
- OlcboxVpnService.kt:900–948 moveToAnotherLine iterates candidates and calls startTransport(candidate, upstream, requestedGeneration, ...) using the same requestedGeneration, after stopMobileAndWait(). Thus generation alone is not attempt identity.
- RustEngineSession.kt:112–153 start stops old engines before selecting RTC/core start; 288 resets health, 294 starts keeper, 315–321 registers callbacks, 323–327 checks generation then marks connected and arms keeper. 375–426 installs keeper under rustKeeperLock; 476–487 stops and clears it. 3598 guards log callback with keeper identity but service receives only generation and mutates evidence later. Old direct reset/ready calls also lack attempt identity.
- 3599's initialized flag rejects cross-generation evidence but cannot distinguish two attempts in the same generation. 3600 proposes a replacement, not an additional lock on the packet path.

RtcAttemptGate creates one token per start, rejects outdated mark/failure/end atomically by identity, invalidates the current attempt on generation change. Caller supplies existing monotonic reset/mark time. No clock read, network I/O, timer, coroutine, recovery call or logging under its lock. Preserve original grace/window/threshold. One allocation per attempt; no packet path change. This is not integrated into the app.

## Executed host test
```sh
kotlinc RtcAttemptGate.kt RtcAttemptGateHostTest.kt -include-runtime -d rtc-attempt-test.jar
java -jar rtc-attempt-test.jar
```
Actual local execution returned 0: PASS same-generation replacement, stale close, generation change, grace and window; PASS 500 concurrent replacements; 30000 stale operations rejected (mark/failure/end). Negative control: replace 'current !== attempt || now - connectedAt' with 'epoch != attempt.generation || now - connectedAt' in noteFailure, recompile with identical test: exit 1, IllegalStateException at test line 16. This demonstrates the helper test detects a generation-only failure guard, not a confirmed real-device reconnect. SHA256 tested source: 7c112164686ec0ef497070c883bf657cae8ea57954821c299b3b18e5db79ba32; test: 5957e1d9156500ac813fe56024a050f96cf8c5579b79f43c73df470c6f7b1def.

## Integration blockers and next gate
Reconstruct composed 316 service and engine; substitute exactly two generation increments with one gate, pass token through reset/start, captured log, ready and failure calls, invalidate exact token at stop before native teardown. Avoid creating a new token before a helper which unconditionally stops old keeper; preserve old reset timestamp and check generation and keeper ownership when binding token. No monitor across native stop, keeper I/O, or requestTransportRecovery. The threshold result can become stale before recoveryJob/status mutation, even when evidence mutation is fixed: need token-aware recovery admission and cancellation semantics, not just another unlocked isCurrent check. A stale beginAttempt with same generation is also not prevented by this helper; verify serialized start ownership and cancellation before allowing begin. Do not integrate until these checks and full Android tests pass. No changes to native 315, keepalive, UI, server, kill switch, routing or build request. No physical Pixel measurements.
