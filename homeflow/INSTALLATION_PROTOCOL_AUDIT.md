# Installation and native protocol audit

Baseline 5b631f8. Run 47629361782 completed successfully but Finder returned real -25211 and TCC remained denied.

Confirmed packaging defect in unreleased AppKit branch: host protocol and title were still 22.3, the same as the existing production host. Installer's compatibility rule would preserve the old host and accept the new UI, so new native functions could be absent while the UI advertises them. Bump native protocol to 24.1 and label V24 audit. This is not a released version.

The old title-only readiness test could accept an old or incorrect local server. Require authenticated identity response, exact expected bundle ID/path, AppKit readiness, process ownership of listener, valid code signatures and CDHash agreement. Do not print local session token.

The old launcher could open a responding local port independently of installed-app identity; now it delegates to native open/reopen. Desktop launcher collision or failure is reported rather than silently overwritten or blocking installation. Explicit --repair-access resets only the three Home Flow services; ordinary installs do not reset TCC. Scope process matching to the current user. No global TCC or Keychain changes.

CI now builds and launches the actual prior V22.3 binary and installs the new audit host through the packaging script, verifies native protocol and installed code identity, repeat-update hash preservation and test state. No downloadable artifact. No interactive grants on the hosted runner. Actual Mac's TCC refusal remains unresolved; do not claim a version ready.

Run 47630056514: prior V22.3 built and launched; new host compiled; package checks passed; migration readiness failed, with no field-level error. This does not establish a TCC cause. Readiness now reports the precise failed field and uses private file-based JSON extraction; CI emits the redacted installed diagnostic on migration failure. No readiness condition removed.

Run 47638261842 (macOS 15.8.2, job 146046404827): migration failed specifically at `static_identity_matches_disk` (raw value `1` instead of `true`). The new installed process was listening with correct bundle identity, static verification OK and both validity statuses passed the preceding installer checks. Source inspection confirms an Objective-C logical expression boxed as an integer NSNumber. The prior Python assertion accepted truthy integer 1, missing the contract violation. Emit explicit @YES/@NO JSON booleans and require `is True` in the actual app smoke test. Do not weaken installer signature, hash, process or path checks. Regression job passed Go, voice and Chromium tests. New fix still requires CI migration and repeat-install verification. This finding is separate from the unresolved user Mac TCC refusal.
