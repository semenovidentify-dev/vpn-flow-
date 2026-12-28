# Obhodus AWG source-only baseline freeze

This isolated public branch archives the exact source already present in public CI; not signed or unsigned APKs, native libraries, keys, credentials, or deployment data. No main/stable changes or releases.

| Material | Immutable origin | Verification |
|---|---|---|
| Android effective source | 35.7.1 artifact 18042634998 and 35.7.2 artifact 18045634560, the source in both is byte-identical | SHA256 3d87e26bfb1f9af517a3f07b178ee96dade9e1880a6dc585f12b8ee64fbbfb1e; 580 allowlisted files, per-file manifest |
| Frame | Artifact 18043174970 | frame.patch SHA256 26a544156563cf23e93912676068d325f709820cffc34cccf763978013f76981; 42 source/asset patch paths, only binary patch existing launcher JPEG |
| Native metadata only | 36.0.5 unsigned artifact 18080228403, source 97b54bec8fa3838f41c7dd400dc3f64699e9fad0 | ZIP digest f94eea3ceb1c5b5a46fbf76cb69004458efd426b9424e52d44e83baf6bd202b5; APK SHA256 45d683b02a6ed42293be3626621386a2ffc475e3e5e2da10ed41fa36342eb1a9; native-36.0.5.json hashes/lengths for ten ARM64 objects (no object bytes) |

Android upstream project pin: `ghostlane-project/ghostlane@9bde5e4c023a96cabc04d43f3a111f9c5d7b433c`. Apply frame.patch; then replace the exact sharedUI Kotlin/resource and Android manifest/XML/proguard trees as the existing RC build does. Source archive allowed contains Kotlin/XML, Compose fonts and route data bundled in the original public CI source (fonts IBM Plex/Space Grotesk, known Xray/rules data paths), not compiled native binaries or personal data. Verify SHA256SUMS and file manifest before use.

## Remaining native rebuild work (not a durable working APK pipeline by itself)

* Rust DNS core recipe: `8c600ac0d396973c8ef6fd75b598dd1a7dcef1cb:.github/workflows/obhodus-3572-dns.yml`, with original native overlay checkout `b8a21a42831a126cc26d139b93f3dba14b1ab979`. Preserve its exact pinned upstream, all native overlays and tests, NDK 28.2.13676358, Kotlin bindings and reports. The native job is an independent build recipe; future caller must run it from source when artifact 18047468023 expires. Expected packaged libghostlane_core.so SHA256 ee1b0f6fb0a6f0b08439f9cd70f5d4fb55f615a315ec364b6723909a3888df55. If outputs differ, block until explained/reviewed rather than silently accepting changed bytes.
* YouTube DPI independent source recipe: `009cc5b4894ca631edbaa4834f68248652bdfcaa:.github/workflows/obhodus-368-apk.yml` lines 914–974. Expected packaged hash 43cc0bd06d47a694b55a1b032f4e81e55ae8bb0c751e9fc070f1721deb2502c1. Rebuild and compare, retain exact source and NDK pins.
* HEV/TUN2SOCKS are rebuilt from pinned upstream and frame/combined AWG patch; the .5 hash manifest replaces expired baseline APK for byte checks. AWG source is pinned by official release resolver and module checksum; its own reproducible build/verifications continue unchanged.
* Existing 35.7.1/2 / 36.0.x APK workflows still use expiring input artifacts until migrated. This freeze does **not** make their scheduled builds durable, and does not authorize public APK publication, owner signing, or installer/catalog configuration. Do not remove any checks when replacing artifact comparisons with SHA manifests.
