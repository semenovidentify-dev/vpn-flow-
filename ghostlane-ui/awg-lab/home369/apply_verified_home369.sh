#!/usr/bin/env bash
# This gate is shared by the x86 proof and the one release compilation.
set -euo pipefail
upstream=${1:-upstream}
lab=ghostlane-ui/awg-lab/home369
python3 "$lab/apply_adaptive_home369.py" "$upstream"
python3 "$lab/apply_lower_panel369.py" "$upstream"
python3 "$lab/apply_static_glass369.py" "$upstream"
python3 "$lab/apply_settings_glass369.py" "$upstream"
python3 "$lab/apply_adaptive_tile369.py" "$upstream" --retire-wifi
src="$upstream/sharedUI/src/commonMain/kotlin/org/olcbox/app/ui"
kotlinc "$src/features/home/ObhodusPhase.kt" "$lab/AdaptiveHome369.kt" "$lab/AdaptiveHome369Test.kt" -include-runtime -d "$RUNNER_TEMP/adaptive369.jar"
java -jar "$RUNNER_TEMP/adaptive369.jar" | grep -Fx 'ADAPTIVE_HOME_369_MATRIX_PASS 3888; CALLBACK_ORDER_PASS'
kotlinc "$lab/LowerPanelGeometry369.kt" "$lab/LowerPanelGeometry369Test.kt" -include-runtime -d "$RUNNER_TEMP/geometry369.jar"
java -jar "$RUNNER_TEMP/geometry369.jar" | grep -Fx 'LOWER_PANEL_369_MEASURED_GEOMETRY_PASS 640'
kotlinc "$src/activities/SettingsMotionPolicy.kt" "$lab/SettingsOpenGesture369.kt" "$lab/SettingsOpenGesture369Test.kt" -include-runtime -d "$RUNNER_TEMP/settings369.jar"
java -jar "$RUNNER_TEMP/settings369.jar" | grep -Fx 'SETTINGS_369_HORIZONTAL_OPEN_POLICY_PASS'
python3 - "$lab" "$upstream" <<'PY'
import json,sys,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
lab,up=map(Path,sys.argv[1:]); receipts=json.loads((lab/'artwork369-receipt.json').read_text())
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assets=up/'sharedUI/src/commonMain/composeResources/drawable'
for name,s in [('obhodus_photo_home_369.png','photo_sha256'),('obhodus_settings_frost_369.jpg','frost_sha256')]:
 assert sha(lab/name)==sha(assets/name)==receipts[s],name
assert sha(lab/'PhotoPalette369.kt')==receipts['palette_sha256']
assert not (assets/'obhodus_photo_home_368.jpg').exists()
manifest=ET.parse(up/'androidApp/src/main/AndroidManifest.xml')
ns='{http://schemas.android.com/apk/res/android}'
tiles=[x for x in manifest.iter('service') if x.get(ns+'permission')=='android.permission.BIND_QUICK_SETTINGS_TILE']
assert len(tiles)==1 and tiles[0].get(ns+'name')=='org.olcbox.app.vpn.service.engine.ObhodusLteTileLab' and tiles[0].get(ns+'label')=='Обходус'
assert tiles[0].get(ns+'exported')=='true'
print('AWG369_APPROVED_ASSET_RECEIPT_AND_SINGLE_TILE_SOURCE_PASS')
PY
# Fingerprint every tracked underlying overlay including native source and artwork.
# Identical to the release proof even when only the trigger workflow changes.
git ls-files -z ghostlane-ui/awg-lab | sort -z | xargs -0 sha256sum > "$RUNNER_TEMP/awg369-source.sha256"
