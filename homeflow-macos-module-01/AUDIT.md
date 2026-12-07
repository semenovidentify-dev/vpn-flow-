# Home Flow — macOS Module 01 (foundation, not a release)

Owner requested native macOS functionality ahead of additional voice library iterations. Installed L26.2; L26.3 has not been installed/tested by the owner. Native base CI36 567757bddceca3a774f3135babadfbe466e60bba.

## Verified baseline
- downloads.go: regular file sorting performs os.Link(src,dst), verifies identity, then os.Remove(src). An interrupted or failed verification/removal can leave two directory entries for the same object. Current cloud preview returns only count/group_count; local UI lists names. Apply returns only moved/skipped. Exact cause of reported long-text error has not been reproduced.
- mac.go: fixed macApps list excludes Freeform. launch_accepted is not verified launch. Existing close/window paths also use this list.
- L26.2/L26.3 have workstation/screenshot -> screenshot_saved with status=saved and ten eligible clips; no new audio necessary, verify selection and result.
- Current terminal preparation/paste separates the command from user confirmation. Preserve that boundary.

## Isolated source artifact
Home-Flow-MacOS-Module-01.zip, SHA256 3022c4e449cc42bfd6c941762a993a26e0e06a82ef6b929249f54c7fb9ad9f2a, generated in current ChatGPT conversation. This commit preserves the audit and integration plan, not the complete archive. Artifact contains two Go packages, files and apps; 19 Linux unit tests passed, go vet and race tests passed (Go 1.23.2 linux/amd64). Two Darwin-only tests included but not run. No Mac SDK or real APFS validation. No integration into CI36 or installed Mac performed.

files: structured actual move report, injected verified no-replace same-volume rename interface, Darwin renamex_np(RENAME_EXCL) candidate (fails closed on unavailable platform/cross-volume), read-only bounded SHA256 duplicate scanning, separates hard links from distinct copies. Test rename mock does not prove atomic macOS implementation. Trusted parent hierarchy is required; further dirfd/concurrent path-change safety before production.
apps: bounded discovery in trusted local roots, reads bundle plist via plutil on macOS, exact name/alias/bundle ID resolution with ambiguous refusal. Freeform fixture works. No launch API integration or native verification yet. Actual localized plist and app metadata need real Mac tests.

## Integration order
1. Replace link/remove with tested exclusive same-volume move; retain plan/confirmation and source/destination identity checks, skip collisions, no copies. Root category layout versus existing organized folder should be user-selectable. Keep past complete report locally; bounded aggregates only to Gemini, no private paths/file names without explicit permission. Report plan versus actual result.
2. Duplicate scanner: owner-selected scope (Downloads, Documents, Desktop first), no automatic deletion, distinct review/Trash confirmation, no system cache/keys/app bundles. Report hard links separately and do not promise APFS reclaim estimate.
3. Catalog installed applications via local trusted roots, NSWorkspace launch and identity verification; keep existing aliases, remove closed schema enum. Resolve arbitrary installed apps without arbitrary executable paths/shell. Add Finder standard folders, Spotlight search, open/reveal, Wi-Fi/Bluetooth sections and AX fallback. Verify native results.
4. Typed skill contract intent/target/validated args/status/safe summary/local detail. confirmed != accepted != failed != ambiguous. Local speech after verified result, Gemini for substantive reports. No further paid audio or redundant samples.
5. Native candidate requires macOS arm64 build, signature/TCC/origin preservation, real regression/rollback. Do not automatically install or deploy. Do not touch other projects. Avoid further untested incremental voice packages until core integration is verified.
