# Stage4: active typed external strategy capability for protected native stage3

Stage3 native candidate commit **84c12ed089d311619fdafd36ce66c1a42dc9b72d** uses bounded C program ABI + pinned UDP/HEV fixture. This module is separate from strategy-stage2, which remains unchanged. It reuses stage2's fixed GitHub transport/provenance, pure old codec for safe migration, and atomic storage backend; all new class names are distinct. No external publication, no APK, no server or native changes.

## Schema and ABI

Capability ID: `byedpi-0.17.3-97bdf6b-obd-typed-wifi-udp-v1`.

`TypedDpiProgram.nativeTriples(): IntArray` returns a new defensive array, 3..33 integers, exactly 3 per step `[op, bytes, anchor]`; UDP fake count is separate `udpFake: Int`. Matches `udp-stage3/dpi_program.h` and `dpi_program.c`.

- op: 0=split, 1=TLS record, 2=disorder
- bytes: 1..64 (positive canonical decimal)
- anchor: 0=absolute, 1=SNI start, 2=SNI middle, 3=SNI end
- 1..11 steps, UDP fake 0 or 1 only.
- Allowed complete text tokens: `-sN`, `-rN`, `-dN`, optional `+s`/`+sm`/`+se` suffix, optional single `-a0` or `-a1`. Every character/token must match. No random/negative/repeated offsets, fake TCP/SNI values, shell strings, host/port, interface, proxy, auth, routing, arbitrary flags, HTTP edits, OOB, TLS version, adaptive groups or unsupported syntax. Order of typed operations is preserved; bounded UDP fake count is independent. Stage3 C generates its own fixed static TLS and UDP groups, never accepts raw argv.
- Stage3 audited exact native behavior is distinct from stage1: `-a1` in candidate now deliberately means one fake UDP packet in guarded physical Wi-Fi UDP mode. It is not discarded, and the protection gate must remain mandatory. Do not send typed program to another/legacy engine.

`YoutubeTypedStrategySource.fetch(ExternalGitHubTransport, previousOrigin)` accepts only stable public GitHub release, exact ref + resolved commit + fixed file path verified by Git object SHA-1 against HTTPS response. This is unsigned provenance, not independent digital signature. Strictly parses all rows; returns candidate typed values, line number and origin, rejects entire unsupported rows, deduplicates structurally equal programs. Raw source bytes are transient; not persisted, published or passed to JNI. No GitHub availability/retry loop here.

Exact external asset audited: v.1.8.3 release commit 0815998d9ed00b9a4e44fde3642a7110b166d8fe, Git blob 5863122486bcf938c51dfb15e52afd13386076b9, 2762 bytes. Expected active typed subset 9/60 rows 11,12,14,25,30,35,48,58,60. The other 51 reject. Real native local TLS/UDP fixture and parser acceptance are not real official YouTube/Wi-Fi/LTE playback proof. Do not market or enable an unproven strategy automatically.

## Probe and persistence

- `YoutubeTypedProbePlan` is manual foreground only, max 9 candidates (all currently supported), one active token at a time, max 6 s each, max 60 s total, stops early for confirmed fast playback ≤2.5 s, revokes on generation mismatch/cancel/inconclusive evidence, no polling or threads. Never create it automatically for passive network events. The caller must enforce deadlines, real protected session teardown/join and route fail-closed. No generic host probe can establish playback success.
- `YoutubeTypedStore` retains external high-water origin independent of saved LKGs; up to 32 HMAC-scoped Wi-Fi network keys, each current + previous typed candidate. Same-version retag/lower release refused. Update metadata does not change current LKG. `begin` issues generation/token; `startProbe` binds one exact typed proof plan; `promote` requires winner for same active token, plan, origin and generation. On confirmed local failure, `rollback` restores previous typed LKG or built-in; no retry loop, and high-water remains. Errors keep previous committed state; ambiguous commit failure blocks external activation. No app-specific OS identity or permissions here.
- `TypedStoreCodec`: OES2 magic, capability ID, strict bounds, SHA-256 corruption detection, <=16KiB. Stores typed integers/origin only (no raw strategies or credentials), verifies every restored enum/step. Reuses `YoutubeExternalAtomicFile` same-directory force/atomic rename/force-dir, no non-atomic fallback.
- Safe OES1 migration: parse legacy state with existing strict OES1 decoder, preserve high-water/last check but **do not carry forward old verified LKG** because old runtime had UDP denied. Use stage3 built-in only after relevant native guard is ready, otherwise existing RTC/hold. Never claim implicit conversion of old proof. Disk is not rewritten just by reading; next explicit observe commits OES2 atomically (even same unchanged release). Failed migration write leaves old OES1 intact. Unknown schema, corrupt record or capability ID mismatch blocks external updates and uses safe fallback without silently resetting high-water.
- Stage3 built-in representation `TypedDpiProgram.builtIn()` = single absolute split 1, UDP fake 0; it is not evidence that stage3 official-app playback works.

## Tests

`./run-tests.sh` compiles new stage4 files plus only required stage2 dependencies. Optional argv path to exact public release asset fixture (check exact blob before parsing; no vendored source). JVM fixtures cover malformed/unknown tokens, ABI bounds/copy safety, provenance/version/retagging, 9 exact accepted rows and 51 rejected, manual sequential caps/fences, atomic persistence and failed writes, LKG generation proof/rollback, bounded network memory, OES1 migration preserving high-water but clearing incompatible proof, and full-size histories. Actual phone/Android provider/filesystem behavior, true YouTube playback and resource use are separate integration tests.
