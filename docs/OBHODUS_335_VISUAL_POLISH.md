# 335 — visual refinement from real Pixel 10 screenshots

Owner approved compilation after UI polish. Base: verified 35.6.334, commit 8a0db6b4024930bcaf08e8c865d073fbcc245a2b, CI 49568845262. Same isolated branch to reuse checked native/Gradle caches; stable 333 and successful 334 commits/artifacts remain intact.

- Shared brand lime #D7FF3E -> #C6E63A, all occurrences in branded Kotlin UI and branded drawable XML. Android PkPalette accent uses shared token. Preserve unrelated semantic colors and existing dark/light surfaces. Light-theme thin radio rings/dots use a stronger same-family #879B21 for white-background visibility; dark mode uses brand lime. Switch stays 44x26dp, white thumb, subtle theme-aware outline.
- Replace button: borderless lime-filled pill with dark ink label for legible small text, rather than low-contrast lime text on white. Keep callback, disabled state and min48dp.
- Smart mode: separate card immediately below server, 12dp gap then 24dp before routing group. Existing 8/40/12/16 row grid, matching 40dp teal robot badge with separate dark asset. Copy exactly "VPN автоматически на LTE"; 5G functionality unchanged. No forced single line at large accessibility font sizes.
- Source-only scope asserted before Gradle; seven actual 334 tests and all previous gates retained. No service, transport, permission, signing, or routing changes. Real light/dark screenshots and font-scale validation still needed after install; CI source checks do not prove pixel-perfect appearance.

Temporary signing, ARM64, no release publication. Owner reports automatic exclusions already selected and initial connection working on real 334. That is not a full automation or energy validation.

CI retry: run 49572907090 stopped before compilation because the effective Android theme uses `flowSystemPalette(scheme)` and provides `palette`, not the upstream default `PkPalette()`. Update the actual scheme-derived palette with `.copy` so all other semantic colors remain unchanged. Preserve exact-scope checks and all tests. No VPN changes.
