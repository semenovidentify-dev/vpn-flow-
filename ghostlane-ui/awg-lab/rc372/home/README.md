# RC2 home full-bleed and continuous ring — exact d85a781 RC1 overlay

Apply `python3 "$HOME_RC2/apply_rc2_home.py" upstream` **immediately after rc37/restore.py**, on both x86 and ARM. Source receipt preserves exact RC1 HomeScreenContent SHA `8ae32fbd...` (matches GitHub rc37/android.json); old portal source SHA guard. No changes to network/services/settings/version/signing. Keep prior five resource package receipts and unit tests as compatibility, but use new assets in actual Home. New asset receipt must be copied into release input / verify assets in APK (`portal37_full_*.webp`, `portal37_frost_*.webp`); old static tests alone not sufficient. No generated/source duplicates outside this overlay need to be committed: include apply script, `next/`, `assets/`, receipts, host test, fixture & capture scripts, verification script. `base/`, old `rc1.patch`, mock JPG, generator source originals not required in repo.

Actual Home uses the opaque original 841×1870 artworks edge-to-edge behind transparent Scaffold, one shared cover transform; no feathered rectangular fit/synthetic field/flat footer color. Width and height always cover all viewport pixels; original proportions preserved, adaptive center cropping (extreme aspect ratios may crop outer subject but never stretch, letterbox or expose background). Existing measured transparent art hitbox, raised CTA placement, semantics and scrolling remain. Frost is sampled from the actual full scene with the same registration via preblurred 210×467 source; it is clipped to the complete card shape and one pearl gradient, no unrelated 25dp strip, duplicate backdrop or full-screen dynamic blur. New full assets 1.3MB. Off/on are originally approved photographs; full warm and ring alpha map use exact same measured mask algorithm as prior approved sweep package (but without feathered edges); center 422.90,994.06 in full source, sweep clockwise from -90. Confirmed ownership gates ON, status unchanged, 270° max waiting with very subtle pulse; confirmation completes remaining arc in 360ms, then exact ON, no network delay. Cancellation/failed/stopping/no-owner/error hard gate visual instantly; visible lifecycle required, hoisted session hides/freezes; reduced-motion static 270°/360°.

## Build and evidence
1. Host unit: `kotlinc "$HOME_RC2/next/sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/RingSweepPolicy37.kt" "$HOME_RC2/RingSweepPolicy37Test.kt" -include-runtime -d "$RUNNER_TEMP/ring37.jar" && java -jar "$RUNNER_TEMP/ring37.jar"`. Expected `RING_SWEEP_37_TRUTH_VISIBILITY_POLICY_PASS`.
2. x86 only: `python3 "$HOME_RC2/prepare_x86_home37.py" upstream` adds non-release effect and angle-bin logs. Preserve root's separate settings motion instrument. No old discrete portal fixture required. After `rc37/prepare_capture.py "$RUNNER_TEMP/capture37.py"`, run `python3 "$HOME_RC2/modify_capture37.py" "$RUNNER_TEMP/capture37.py"` (before or after root's settings/version string substitutions). Standard capture verifies ≥10 actual monotonic angle samples before 270°, that waits don't exceed ceiling, no restart on settings reopen, completion from pending to 360 after synthetic proven global state, reduced motion static. Existing screenshots/state/CTA timer/gesture/settings/no-network tests retained. These are debug synthetic UI owner injection tests, not physical network tests.
3. After capture, `python3 "$HOME_RC2/verify_visual37.py" ui-evidence` checks actual Off/On screenshots center + edge pixels against a single plausible full viewport Cover transformation. Gate requires both center and edge RGB mean delta <23/<25. Old RC1 real captures correctly fail (39.68 Off /53.07 ON), direct full cover synthetic passes (0.22/0.24). Pillow needed. Also manually inspect actual `portal-cancel-off`, `portal-global-on`, `portal-sequence-*`, compact and dark screenshots for card seam/contrast and cropping. `visual-reference-*.jpg` static design illustration only, not Android proof.
4. New receipt must check actual assets in APK as well as old receipt. To verify exact WebP bytes without extracting private package files unnecessarily:
```
python3 - "$apk" "$HOME_RC2/asset-receipt.json" <<'PY'
import sys,json,hashlib,zipfile
r=json.load(open(sys.argv[2]))
with zipfile.ZipFile(sys.argv[1]) as z:
 for n,s in r['assets'].items():
  m=[p for p in z.namelist() if p.endswith('/'+n)]
  assert len(m)==1,(n,m)
  assert hashlib.sha256(z.read(m[0])).hexdigest()==s['sha256'],n
print('RC2_PACKAGED_FULL_PORTAL_ASSETS_PASS')
PY
```
5. Source/local fixture exact apply and debug instrumentation passed. Capture script syntax compiled Python. No Android compile, no CI, no push, no live server modification by this agent.
