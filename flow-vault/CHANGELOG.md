## 0.8.5-alpha (backup failure states and authenticated replay integrity)

- Backup picker replacement/cancel/failed read clears previous selection; show sanitized selected filename and separate backup notices across ordinary reauthentication. Detect lost prepared export after Activity recreation, verify written bytes when SAF provider permits, explicitly report unverifiable or mismatched readback. Shared 5 MB export/import cap and early FVB1 header/size screening (not authentication).
- Reject conflicting duplicate IDs within a backup; count exact duplicates and local-ID conflicts, preserve local records and avoid empty commit/history entries. Reject malformed required record fields/blank IDs; ordinary vault load/save rejects duplicate IDs rather than silently overwriting.
- Authenticate every queued envelope, including apparent same-ID replay; differing credential/origin collision fails closed and preserves queue. Canonical explicit login equality ignores unrelated custom metadata without guessing ambiguous aliases. Background duplicate event ID is not falsely acknowledged as an identical credential.
- Regression tests cover exact backup size boundary, wrong/truncated/tampered input, malformed IDs, collision/dedup and real SAF selection/error states on dummy emulator. Save-only policy, existing FVB1/AES/Keystore schema, package, signing type, network/permissions and UI visual system remain unchanged.

## 0.8.4-alpha (bounded safety and lifecycle audit)

- Verify ordinary vault ciphertext write after explicit fsync; inbox keeps verified readback and adds explicit fsync. Preserve lone interrupted .new files rather than silently treating them as fresh empty data. Process-wide lock serializes vault operations and full inbox merge transaction.
- Best-effort zero temporary plaintext, password and derived-key byte/char buffers; immutable user records are not promised to be securely erased from memory.
- Clipboard lease retains only a random ownership label/deadline; one timeout and best-effort retry on foreground focus, without monitoring clip contents or clearing a differing clip. Keep sensitive hint; failed copy no longer reports success.
- Clear decrypted state on Activity destruction; explicitly notify when an import arrives during a prior authentication instead of silently discarding/reusing that authentication.
- Backup KDF and document I/O off the UI thread, with explicit authenticated foreground epoch guard before restore/export handoff and no duplicate backup actions. FVB1 format, auth requirements, provider policy and display/UI retained.
- Added regression tests for interrupted atomic writes, clipboard ownership, wrong/tampered backups; actual dummy imported records and deletion survive new authentication/process restart; optional SAF diagnostic. Debug alpha signing unchanged; do not treat as production security certification.

## 0.8.3-alpha (measured filters and system provider presentation)

- Measure the actual icon/text groups at current display density and font scale. Distribute spare width evenly, keep search/filter outer rails aligned, center each group, no border or ripple. Scroll only for genuine physical overflow.
- Hide the template selector when there is no choice; show «Без шаблона» as the user-facing option (stored type unchanged).
- System save provider label «Ключи», separate flat transparent service vector without adaptive background/shadow, and plain system-owned local encrypted-save description. Android controls actual consent rendering; no custom overlay, autofill output, permissions, or auth/schema changes.
- UI pixel edge checks and selected-state screenshots at normal, large-font and enlarged display density; real native dummy consent, Yandex/GitHub selection, clipboard and auth checks preserved.

## 0.8.2-alpha (live UI refinements)

- White system cold-start splash with the approved adaptive icon; system light/dark theme restored before normal activity content.
- Unified centered empty-state artwork for empty storage, empty category and absent search results.
- Detail-level deletion with a secure, explicit confirmation; larger Back touch area without changing the approved glyph. Visible category/template selection in the secure full-screen editor; rare metadata stays collapsible.
- Shared neutral surface token across search, option capsules and soft fields, stable filter/search outer rails at normal and enlarged text, one short color-only selection motion, no Material ripple/outline on option capsules. Removed inactive sync placeholder, clipped history indication; cached stable sorting/filtering without changing stored format.
- Exact GitHub classic token and whitespace regression tests; independent dummy-only cold-start selected-text diagnostic tests both API shapes. No network, autofill output, auth bypass, or cryptographic schema changes.

## 0.8.1-alpha (display name and diagnostics)

- User-facing app name «Ключи»; package ID, data and encryption identifiers unchanged.
- Real emulator icon-area filter test uses measured screenshot coordinates and verifies Telegram glyph is actually removed/restored, independently of transient accessibility node availability.

## 0.8.0-alpha (editor, settings and recognition)

- Vault uses a consistent blue-only UI accent, larger add control, stable category selection motion, aligned search clear, centered empty-state key mark and full-size secure editor with fixed field labels.
- Settings organized into concise sections; actual system provider status and accurate save-only limitations remain visible.
- Explicit selected-text import normalizes only outer whitespace around a whole recognized API shape. Unknown text remains unchanged; edits still require authentication and explicit Save.
- Launcher visual direction: Pixel Expressive-inspired white adaptive base, softly rounded original geometry and restrained two-stop local gradients following each shape. Use harmonious blue/periwinkle with a subtle pink accent; no external shadow, hard offset edge or glossy highlight. The themed monochrome layer must preserve the true cut-out silhouette.

## 0.7.0-alpha (selected text import)

- Android selected-text action «В Flow Vault» alongside Share. Explicit text/plain only; no replacement text returned. Normal authentication, in-memory bounded review and explicit Save remain mandatory.
- Offline Yandex Cloud API-key shape recognition as editable suggestion, not proof of origin.
- Original rounded keyring silhouette, matched ring segments and a clean flat blue retry control. The already verified encrypted native password queue stays unchanged.
- Independent test fixture exercises selected-text action and external PROCESS_TEXT fallback.

## 0.6.0-alpha (encrypted native save inbox; test release)

- Native Android Save consent now writes only a bounded, app-private encrypted inbox, then returns to the source app. No Activity launch, Dataset, automatic filling, browser/web forms, or network.
- Standard RSA-OAEP SHA-256/MGF1-SHA1 wrapping with auth-bound Android Keystore private key and per-entry AES-256-GCM; public-key encryption only in the provider. Verified atomic queue write before Save success; verified authenticated vault commit before acknowledging the inbox.
- On a normal foreground system unlock, drain the queue, retain crash-replay IDs and deduplicate unchanged credentials without overwriting changed passwords. No ready key or full/corrupt queue fails closed.
- Source metadata and installed app icon are local; icon only when the recorded signing identity still matches, otherwise use bundled/fallback service glyph.
- Classic blue Vault-only accent and minimal two-key unlock layout.
- CI native fixture uses a disposable emulator PIN through system UI, checks OS consent, encrypted queue, source-app continuity and next-auth import; report actual stages separately from regular unit/UI checks.

## 0.5.0-alpha (native save and visual refinement)

- Save-only Android provider checks the source package's exact current signing-certificate set across system-confirmed native save when available; rejects changed signatures. Missing identity remains compatible with manual authenticated review.
- Source-app identity is encrypted provenance metadata only; no permission, future autofill consent, automatic fill, datasets, or web capture. An edited secret clears old provenance. Ordinary encrypted records and backups remain compatible.
- Refined centered service hero, consistent title/category rhythm, plain aligned detail fields, responsive service/category glyphs, graphite Edit control, white plus and a minimal glass-styled retry screen.
- Redacted Item string representation; tests cover source identity, malformed identity, legacy records, safe service binding and actual Android UI.

## 0.4.0-alpha

- Refined accessible visual grid: standalone search and three softly tinted category chips, aligned service icons and scalable type (16/14 sp by default), compact management glyph, saturated glass-style add; no row dividers, trailing arrows or visible tags.
- Authenticated detail navigation and cards share a single inset/spacing scale. Explicit login fields visible; sensitive fields remain masked and tap to reveal/copy.
- Hardened editor dialog autofill exclusion and secure window; explicit paste/Share/save review expires in two minutes and locks/discards on background. Google API recognition avoids guessing Gemini. Native save-only provider does not replace full autofill.
- Quick import using Android Share (text/plain) or explicit Paste; local high-confidence API key suggestions are optional and editable.
- Optional experimental Android Autofill provider: save prompts for supported, clearly hinted native app password forms only. Android confirmation, vault authentication and explicit local Save required; no automatic fill, browser/web credential capture, network transmission, or background clipboard monitoring. Selecting this service changes Android's active AutoFill provider.
- Pending imports are in-memory and expire after two minutes; no credential text is included in launch intents. Existing storage/backup remains unchanged.

# 0.3.4-alpha
- Quiet list and grouped details without row separators; consistent whitespace. Compact search icon opens focused search; only All/API/password filters visible, automatically order dated entries by expiry and undated by title. Existing categories remain intact.
- Small neutral glass-style management access next to search and orange glass-style add control without drop shadow.
- Compact detail header with native back and edit; show explicit login/username fields only, secrets remain masked and tap-to-copy. Removed persistent help caption.
- Test-only retry-flow fixture and tap coordinates updated to capture clean actual screens and verify clipboard.

# 0.3.3-alpha
- Automatically prompt for the device's system biometric/PIN auth on launch and after background timeout, with a manual retry on cancel. Manual lock stays locked until requested.
- Clean main list: search and softly color-coded category icons, no header or duplicated controls; single add control. Removed tabs and favorites UI, retained stored metadata and all backup/lock/management features. Orbit status is in management only. Added Yandex OAuth template and offline Я glyph.
- Fix emulator interaction test for detail preview and secure retry-screen capture.

# 0.3.2-alpha
- Calm Apple Passwords-inspired grouped list and full detail page; no repeated action rows. Tap a field to reveal/copy, tap Edit to manage and delete with confirmation.
- Optional site URL and creation/modification timestamps; previous records and backup format remain compatible, unknown legacy creation dates retained.
- Recognizable offline service vector icons, fallback monograms; no new permissions. Simplified lock screen.

# 0.3.1-alpha
- Native visual polish inspired by Sales Flow: compact typography, rounded neutral cards, four icon dock, aligned record actions, clean light/dark palette. Local storage and authentication unchanged.

# Изменения

0.3: шаблоны, доп. поля, сроки, история, тесты на эмуляторе.
0.2: копии, категории, избранное, тайм-аут.
0.1: локальное хранилище.
