# MusicFlow development checkpoint — 2026-12-04

## 2026-12-04 — explicit remote controller close (Android 0.1.16 candidate)
- User confirms Mac 0.38.3 artwork/ambient recovery and 0.38.4 visual changes; requests additional spacing and same 72% icon opacity. Mac 0.38.5 candidate packaged separately from 0.38.4 with CSS-only changes, 12 other embedded assets byte-identical and 1969 code-page hashes verified; 29 prior functional JS checks reran successfully. Browser visual test blocked by environment. No private binary/ZIP committed.
- Physical Pixel report: closing app and dismissing system player still leaves two volume sliders. Previous Activity onStop always left the remote foreground service alive; task removal had no stopWithTask flag. Explicit finish now stops the service, task removal stops it via manifest, ordinary Home retains the remote session, and explicit Close controller custom action/notification action dismisses without sending pause/stop to Mac. onDestroy releases MediaSession and notification. Added independent pairing smoke lifecycle test with active remote state; actual Pixel SystemUI may retain a historical tile, so validate live route separately. Existing Mac and extension unchanged by this Android commit.
- CI #52 built successfully and confirmed real UI geometry; swipe test observed zero commands before settling. Wait for actual command before evaluating settled DOM to avoid early success; do not treat as proof that gestures are fixed. New CI pending; no physical-device claim.

## 2026-12-04 — physical Pixel feedback and Mac resource investigation
- User reports Android 0.1.15 candidate still shows the old one-row design, pause resets timeline, selecting queue tracks can show the previous artwork or visible loading; swipes not clearly improved; native shade controls appear better. These are user observations, not emulator measurements.
- `remote.js` 0.38.1 accepts numeric `progress=0` unconditionally in its original `updateTimeline`; `renderLibrary` replaces its entire list when track identity changes. Those are source-level candidates for the reported pause/queue issues, not proof of the actual adapter/server response. The actual Mac adapter and Go sources remain unavailable here. Never hide a legitimate seek(0) or claim the server is fixed without tracing live status/ack.
- CI #51 build, Lint, endpoint/browser comparison and pairing smoke passed; full-UI Android check failed attaching Playwright to API 36 WebView on `Browser.setDownloadBehavior` (unsupported browser context management). Set `noDefaults:true` on the existing pinned Playwright 1.65.2, and save a pre-inspector diagnostic screenshot. New CI pending.
- Added `mac-resource-patch/prepare-layout.cjs`: verifies the original CSS SHA-256 against the packaged 0.38.1 provenance and produces a separate candidate stylesheet, scoped to native-app. This moves the approved two-row CSS into the same-origin resource instead of depending on an inline style tag; tests exercise strict style CSP without injection in Chromium. Actual live Mac CSP is not confirmed. This is a source resource candidate, NOT a repackaged/signed Mac app and not a Go rebuild. Do not overwrite installed app. No new polling, playback or adapter changes in this checkpoint.
- Original Mac archives are not in the chat handoff ZIP. They were located in the previous local Work workspace `~/Documents/ChatGPT/ContexFlov/musicflow/dist/`; need the verified Mac/source-and-tests archive or access to that workspace to package safely. No user archive or private key was committed. Next: validate CI and inspect real Mac status/cover responses and adapter, then package the confirmed resource patch and test against live installation; no physical-device claim.

## Current checkpoint: Android 0.1.15-alpha

Continued from the supplied Work handoff. Starting branch HEAD was
`afa70c93e8959a9bb934fa859bc3607e64b08333` (0.1.14); its existing CI #50,
run `47352781672`, was confirmed successful and was not rerun. Work baseline is
the available 0.1.7 APK (versionCode 8) and the actual packaged Mac 0.38.1 web UI.
Only `musicflow-android/` and its own `musicflow-android.yml` workflow changed.
Installed Mac, Chrome, main, VPN Flow and Music Ducker were not changed.

### Findings and change

- Both the Work web code and 0.1.14 could fetch the same neighbor twice: an
  in-flight adjacent prefetch plus a current-cover request. The 0.1.14 80ms
  timeout did not deduplicate slower responses. A second object URL/decode was
  also created when promoting an already cached neighbor to the main cover.
- The new Android adapter shares one in-flight request per source, reuses the
  decoded image/URL, ignores stale completions, holds the last decoded cover,
  and defers new cover/thumbnail work while a cover pointer is held. Original
  swipe handlers still choose exactly one playback command. Cache limits remain
  six covers and fifty queue thumbnails; normal polling intervals are unchanged.
- Ambient rendering retains the same 64px blur/saturation and crop but caches
  the raster directly in a canvas. It removes PNG/base64/Blob conversion and
  the second image decode; the previous rendered backdrop remains until ready.
- Actual Android 17 WebView verification confirms the two-row design, 84px
  primary, 64px skip buttons, 48px secondary targets, zero primary border and
  backdrop filter. Skip glyph color is explicitly 72% white. Real full-UI
  screenshot tests replace the use of pairing-fixture images as design proof.
  These checks do not prove why the user's earlier install looked different.

### Verification and limits

The exact packaged HTML/CSS/JS/optics bytes are checked into
`tests/fixtures/mac-0.38.1/` with SHA-256 provenance, without the Mac binary or
private data. The test server supplies synthetic tracks and landscape covers.
`real_ui_browser.cjs` compares Work web behavior, pinned 0.1.14 overlays and the
new adapter on those same bytes. In one controlled run with a 900ms delayed
neighbor, gesture-start to settled cover was 1425 / 1444 / 991ms respectively;
requests for the target were 2 / 2 / 1. Warm reverse swipes made zero target
requests in all three (672 / 674 / 687ms). Median frame interval was ~16.7ms,
with no >25ms frames in that run. These are desktop Chromium observations,
including gesture/test settling time, not Pixel FPS or a statistical benchmark.
Held/cancelled touch, delayed stale responses, pause/explicit seek zero, lyrics,
visible queue thumbnails, bounded caches and five viewport sizes pass.

Local Gradle candidate/release compilation and candidate Lint pass, as do the
Endpoint, ConnectionProbe, VolumeRequest and MediaPositionGuard Java suites.
The actual APK passes 14 checks on an isolated API 37 ARM64 emulator: complete
UI and design geometry; touch next/previous and single previous tap; pause
position/seek/lyrics; queue images; native remote session; hardware and screen-off
volume; system MediaController play/pause/previous; and reentry preserving the
same WebView/process. A 17-second background window made zero WebView requests
and one native status request. Reentry uses the session Activity intent flags,
not a claim of physically tapping the SystemUI tile. No JS or Android crash was
observed. Screenshots are actual 1080x2400 emulator captures.

The existing CI now builds once and reuses the APK for API 36 pairing and full-UI
tests; browser comparisons use the same packaged assets. Full-interface PNGs
and pairing diagnostics are separate artifacts. Check the workflow result for
the checkpoint commit; local results alone do not establish CI success. Do not
dispatch another build while the push-triggered run is active.

Physical Pixel 10/Tensor smoothness, battery and thermal measurements remain
unverified. The controlled comparison does not reproduce every subjective swipe
regression reported on the phone. Complete Go sources are still unavailable;
none are reconstructed or claimed, and no desktop installation is replaced.

### Installable test artifact

VersionCode 16 / `0.1.15-alpha-candidate`, label **MusicFlow Test**, package
`media.musicflow.remote.candidate`. This debuggable, test-signed APK installs
alongside the existing MusicFlow, preserving its pairing and avoiding the
different-certificate update problem. Pair the test app separately. The locally
verified APK SHA-256 is
`69db0111b4ff2ef1112d859f6d824318ebb24bdd5703f4681b969c456950ccef`.
Its signature verifies (v2); it is not a production release. The standard
release build remains unsigned. No certificate/private key is committed.

## Previous checkpoints

User device: Pixel 10 / Android 17 / Tensor. Base Mac release is 0.38; do not install the 0.39 source patch. Do not modify VPN Flow or Music Ducker.

The user supplied `MusicFlow.zip`, containing a complete Apple Silicon 0.38 app, identical to the installed runtime. It does not contain Go sources. Its embedded web UI and extension assets were recovered and checked against the Go embed descriptor hashes. Mac 0.38.1 is explicitly a resource update of that verified binary, locally ad-hoc signed, not a Go rebuild or notarized release. Full Go sources remain needed for future server changes. The installed Mac app was not replaced.

Mac/Chrome fixes: previous tap and back swipe select the previous track directly; pause freezes the MediaSession-derived position; each queue row uses its own artwork; visible thumbnails are decoded to 96px with bounded work/cache; hidden UI starts no new polling/art requests. The installed seek fix is retained. The 0.38 visual design is preserved. The rebuilt Mac server was run on an isolated port with a disposable user directory and validated for auth, exact assets, extension 0.20.1, command/poll/ack and status-wait behavior.

Android 0.1.7-alpha (versionCode 8) implements native remote MediaSession, VolumeProvider, system controls and foreground volume keys. The WebView forwards its own status responses through an origin-scoped port. Background WebView timers stop; native refresh is 15s playing / 30s power-save or thermal / 60s paused, with bounded retries and idle termination. The server has no push endpoint. No local audio, wake lock, foreground WebView polling loop, boot receiver or alarm is added. The user's current explicit request for a lightweight native remote session supersedes the older foreground-only experiment restriction.

Build: SDK/target 37, AGP 9.3.3, Gradle 9.5.0, Build Tools 36, Java 17, no Kotlin runtime. Local Gradle debug/release build and Lint completed. API 37 ARM64 emulator checks cover LAN permission, bad key, MediaSession, hardware volume, background request counts, pause position, previous, screen-off volume, saved pairing and settings fallback. Physical Pixel/Tensor power, thermals and smoothness still require device measurement; never report emulator timing as measured phone GPU performance.

Only MusicFlow Android paths and its own build workflow are changed in this repository. Mac/Chrome sources, packaging scripts and verification reports are delivered separately with the local release bundle. Standalone APKs use a local test certificate, not the previous CI signing key. Keep signatures and test provenance explicit.

## Android 0.1.8-alpha candidate (2026-12-04)
User-confirmed baseline: Mac 0.38.1, Android 0.1.7-alpha, Chrome Music Flow 0.21.x. Keep Music Ducker and installed desktop assets unchanged. One candidate includes exact Music CDN allowlist, bounded 256px MediaSession artwork (separate worker, 2 MiB RAM cache; validated public 400px CDN or paired Mac fallback, no redirects or public pairing credentials), FLAG_SHOW_UI through the remote MediaController, disabled/hidden Android-only web volume controls (hidden compatibility DOM retained because Mac 0.38.1 JS accesses it), and a native inline pairing/recovery screen without cancel-to-empty behavior. Required Android LAN permission prompt remains OS-controlled. No polling interval changes. Actual Pixel notification appearance, volume panel and artwork latency need device verification. CI build and smoke pending at commit creation; no physical-device claim.

## Android 0.1.9-alpha layout candidate (2026-12-04)
User installed 0.1.8-alpha and reports faster cover loading; retain artwork worker, 2 MiB cache, remote volume path, all playback and polling logic. User reports overly low player layout, dark status-bar strip, slow first launch, turquoise/misaligned text cursor, unnecessary pairing help and access settings button. Remove helper and redundant settings button; retain the OS-required LAN permission request and inline denial text. Native theme uses dark splash + brand accent; vertically centered field with orange cursor. Lazy WebView construction until successful local probe avoids Chromium init on unpaired first launch; first status-probe check runs immediately, then 250ms while pending (same network call). WebView full bleed; native insets applied to control grid only, Android-only fixed top margin for playback buttons instead of auto spacing; no Mac asset mutation. Chromium layout preview using actual Mac 0.38.1 HTML/CSS, synthetic art and 32/24 logical px insets checked at 412x915, 360x800, 393x780, 412x820; not an actual Android screenshot. CI emulator screenshots and native build pending. User requests screenshots before APK delivery. Do not send unverified APK or modify working desktop/extension/Ducker.

## Android 0.1.10-alpha (2026-12-04)
User clarified: keep header, cover, title and timeline geometry from 0.1.9 preview; center the five playback buttons slightly below midpoint of cover-bottom to display-bottom gap. Equal flexible margins plus bounded bottom padding; tested on 5 Chromium viewports with real Mac HTML/CSS and synthetic artwork (412x915 center 56.9% of gap). No new rendering loop. Android-only pause timeline guard wraps existing updateTimeline: known same-track transition from playing to paused with missing/zero sample retains last position; real nonzero, explicit seek/previous/next/select, new track and playing reset are accepted. Tested 11 cases using actual original timeline functions in Node VM. Limitation: an external seek to exact zero while already holding an ambiguous paused zero cannot be distinguished without adapter evidence; physical device test pending. No new desktop or extension changes. 0.1.9 CI completed successfully; do not send its APK. Screenshot before APK as user requests. CI candidate pending.

## Android 0.1.11-alpha candidate (2026-12-04)
User approves 0.1.10 layout, reports worse swipe and ambient continuity, slow artwork, and paused timeline reset despite previous guard. Keep 0.1.10 button layout, add adaptive 16–24px track top padding and 8–16px timeline margin. Actual Mac 0.38.1 HTML/CSS/JS reviewed: artwork hides before decode; ambient source swapped before decoded. Android presentation guard freezes before sending pause, holds through stale playing/zero before ack and paused/zero afterward; explicit seek/new track accepted. Preserve last decoded art during loading, reuse in-flight neighbor prefetch with bounded 180ms wait, preblur 64px image via async toBlob, replace after decode. No new polling loop, no playback retry, no desktop extension or artwork service changes. Browser test used actual HTML/CSS/JS with mocked local fetch, verified actual button click plus simulated stale and repeated zero replies, explicit seek, 800ms delayed artwork transition, five viewport geometries, no JS errors. No device performance claim; original 0.1.10 CI passed but not user pause. Real Pixel verification needed. CI candidate pending. User wants preview before APK.

## Android 0.1.12-alpha lifecycle candidate (2026-12-04)
User reports setup screen flashes on returning to app and via system media panel, layout approved with subtle spacing; performance of original Work build better. Root cause in source: connect() unconditionally opens pairing even for saved validated origin/key; session PendingIntent had no reuse flags, activity standard launch mode. Skip pairing for matching saved credentials, explicitly restore remote controls after verification even without pairing panel, reuse top activity via singleTop and CLEAR_TOP|SINGLE_TOP, no new-intent reload. Keep first-run/manual setup and real error recovery. Add reentry smoke using session intent flags (not a physical SystemUI tile tap). All 0.1.11 visual guard/spacing, artwork cache and polling unchanged; physical Pixel behavior unverified. Next audit: compare Work 0.1.7/0.38.1/Chrome 0.20.1 to current under real-device profiling, fix root causes rather than accumulating JS wrappers; user wants complete source archive and Work prompt. No new APK until CI complete.

## Android 0.1.13-alpha candidate (2026-12-04)
User confirms 0.1.12 swipe is smoother and notification reentry opens correctly; preserve both. Reports slow cover and ambient update, repeated visual loading on resume, SystemUI/lock screen timeline stuck at track end after skip, title and timeline need more air. Increase title top padding 10–36px and timeline margin 6–26px responsively, keep shell/header/art/button layout. Hold last visual data for up to 2.5 seconds of transient empty resume, suppress duplicate forced tick when fresh/in progress. Reduce in-flight prefetch wait from 180ms to 80ms, restore original 64px synchronous encoding while keeping decode-before-swap (avoid async encoder queue). Actual Work HTML/CSS/JS fixture Chromium test passed pause, explicit seek, 800ms delayed artwork transition, empty resume, five viewports; no errors. Native position guard briefly reports unknown rather than inherited track-end sample, two bounded post-skip/seek status checks (350ms/900ms) without increasing normal polling. 11 position assertions and settle signal passed local javac; no real Pixel/SystemUI or live cover latency claim. CI pending. Further Work audit should measure CDN/Mac/Chrome path and remove redundant wrapper work rather than accumulating changes; complete Go source/current native Ducker 1.4.2 unavailable. No Mac/extension/Ducker changes.

## Android 0.1.14-alpha (2026-12-04)
User approved two rows and subtle translucent orange glass with no extra borders. Static Android-only CSS: 84px primary, 64px skip, 48px repeat/lyrics grouped symmetrically under primary; adaptive smaller screens maintain >=48px target. No new backdrop-filter, animated optics, JS handlers or transport changes. Preserve approved cover/title/timeline and previous 0.1.13 behavior. Actual Mac HTML/CSS fixture Chromium test passed five viewports including 360x640 after ensuring middle columns min 48px; screenshot synthetic track, not Pixel. Extend emulator fixture to verify two-row geometry and no primary border. 0.1.13 CI succeeded. Work handoff must compare baseline vs current; fix cover duplicate requests and underlying pause/position behavior, measure latency/frame pacing, preserve functions and design. Full Go source and installed Ducker 1.4.2 unavailable. CI pending.

## 2026-12-05 — CI 54 gesture diagnosis
HEAD 1864503: CI 54 completed with failure at first real swipe; five artifacts available. Geometry correction did not resolve command delivery. Install bounded passive capture-phase pointer/touch tracing before first swipe and include it in failure-state.json; no production handler, polling or layout changes. Diagnostic distinguishes missing input, cancellation and events targeting outside the cover. No new runtime tests performed at commit time; wait for push CI. Full Go source still missing.
