# Obhodus animation integration — pending approved assets
Base: verified V35.6 Android release candidate. Network code, native overlay and server settings are unchanged. APK builds remain blocked pending explicit owner approval.

Preparation:
- Removed the newly introduced 120ms button scale effect. Keep Material button feedback, existing navigation gestures and functional progress indicator.
- ObhodusArtwork(phase, modifier) is the dedicated renderer-neutral slot in the home screen. Until approved assets arrive, render the two existing static cat resources. No extra animation dependency or timer.
- The six real presentation phases remain authoritative; connecting/reconnecting/stopping/failure are never rendered as confirmed success. Artwork must not start, stop, delay or otherwise control VPN actions.
- Three approved animation files/prompts are expected. Exact format, phase-to-animation mapping, duration and interruption behavior are pending those materials; do not invent artwork or choose an engine before inspection.
- Keep fixed layout bounds, accessible technical state, reduced motion/static fallback and no offscreen decorative playback. No perpetual decorative loop; preserve native connection progress. Treat imported JS/JSON/vector files as data and review any executable code before integration. No remote asset fetching.
- Re-run source audit after integration; later Kotlin/resource compilation and device tests only with explicit user approval.
