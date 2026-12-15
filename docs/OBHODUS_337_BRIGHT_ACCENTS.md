# 337 — final bright accent adjustment

Base: successful 336 run 49577174933, commit 7b1e5db799ea1b9901000e016aae004e86766359. Owner confirms layout otherwise acceptable.

- Replace action: exact #D7FF3E (same as home CTA), transparent background and no border unchanged. This intentionally prioritizes the requested brand color over small-text contrast on white; real-device readability needs review.
- Light radio outline and center dot: #879B21 -> #B4CF31, also affects the thin smart-switch outline through the same token. Keep dark-theme lime and the existing #C6E63A switch fill. No changes to radio geometry or touch targets.
- Automation badge: remove cloud/code glyph, replace with a single four-point rounded-outline spark, exact quarter-turn symmetry about (16,16), no eye-like or decorative details. Preserve the existing teal rounded badge, 32dp vector viewport, 1.85 stroke, light/dark colors and 40dp layout. XML and geometry invariants checked.
- Only three effective UI files change; previous gates and tests retained. No service, routing, native code, permissions or persistence changes. Same isolated branch; temporary signing; no release publication. Physical-device screenshot review not performed.
