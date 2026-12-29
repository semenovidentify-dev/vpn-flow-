# Obhodus 1.1.1 interactive optical experiment

Independent overlay for verified 1.1.0 recovery base `edf27cd6dddcbc1dad9560be3a66e0ba551174fd`. Run **after** all existing Work 1.1.0 exact overlays/hash checks and the separate verified water-only optical renderer/asset pack. It is not a patch against 1.0.7 or a replacement for the existing CTA/route/quick settings transport.

```
python3 obhodus-optical111/orb/apply_interactive111.py upstream
cc=upstream/sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home
kotlinc "$cc/OrbGesturePolicy111.kt" obhodus-optical111/orb/OrbGesturePolicy111Test.kt -include-runtime -d "$RUNNER_TEMP/orb111.jar"
java -jar "$RUNNER_TEMP/orb111.jar" | grep -Fx 'OBHODUS111_ORB_TAP_DRAG_WATER_MULTITOUCH_CANCEL_GEOMETRY_PASS 354'
```

`assets/interactive-orb.webp` is root's exact raytraced alpha-isolated 208×208 sprite, SHA256 `31541d7a7f5d239a17ccc304f633f2a208181452a06c626b5f9ee69d0912fddb`; canonical registration 432×970 at (216,273.1), radius59.6, water surface354.05. Water-only still/phase images must exclude the sphere and its baked reflections. The separate renderer module is responsible for that and keeps old release intact. Overlay checks unique anchors and installs sprite, Kotlin sources, root arbitration and Home artwork in the real entry. It does not update variant version code or trigger builds; release integration owns these.

Interaction: true Start only from visible orb tap or deliberate down release; bounded horizontal drag and spring-back, water touch ripples with perspective falloff, clear upward gesture in central hidden zone for actual Stop/Cancel, no other VPN actions; current Android CTA unchanged for accessibility and setup. Root settings swipe retains all areas except real orb/hidden-zone as identified by the same hit policy; intervention is limited to measured artwork bounds (avoids CTA/gear). Confirmed VPN phase alone controls lime in renderer. Orb is clipped at the actual water surface and ends fully out of sight in pending/connected; restore upon disconnect/failure. Stable-state ripples displace a clipped annulus of the exact full-size GPU Canvas texture with perspective compression; moving pending/proof uses subtle highlights, never stale static patches. Render loops only while finite sphere settling or ≤5 finite touch pulses are active and Home/lifecycle are visible. Reduced-motion disables autonomous motion/pulses.

Local validation: original synthetic smoke and actual effective Work 1.1.0+QR source combined apply passed. Existing settings artwork blur preserved around both water and orb in a single underlying layer. No local Kotlin compiler/Compose Gradle Android toolchain available. Real effective-source and compile verification must happen in ARM64 release CI; no Android physical device or x86 emulator run. Host test is an exact Kotlin source behavioral matrix; it is not claimed passed until runner executes it. User must verify feel, performance, actual Pixel gestures and network state on physical hardware.
