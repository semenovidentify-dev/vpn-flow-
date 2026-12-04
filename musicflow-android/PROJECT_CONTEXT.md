# MusicFlow development checkpoint

- Stable user installation: Mac 0.38 + seek fix; Android 0.1.2. Do not overwrite with unverified binaries.
- Last green Android CI: 47208863302. Last failed CI: 47211587424, SDK 37 unavailable. This commit restores the green build toolchain while preserving the runtime permission path and adds adaptive icon resources. SDK 36 emulator does not prove SDK 37 permission behavior.
- Mac 0.39 source-only changes exist in prior conversation artifacts; full Go source still missing. Back button and swipe should both send previous. Fix pause position and lyric selection, use bounded visible-row thumbnail cache; keep 0.38 visuals and responsiveness. Chrome icon pending integration.
- Next: verify current CI, then prototype opt-in native MediaSession with bounded/event-driven background sync and lifecycle tests; no continuous WebView background polling. Do not affect VPN Flow or Music Ducker.
- Pixel measurement: rAF intervals median 8.3 ms, p95 9.3–10 ms, not physical GPU FPS. No actual device test in this checkpoint.
