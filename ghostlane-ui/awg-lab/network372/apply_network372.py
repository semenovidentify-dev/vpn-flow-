#!/usr/bin/env python3
"""Source-only network overlay. No Gradle, APK, CI, upload or publishing."""
from pathlib import Path
import hashlib,json,subprocess,sys
here=Path(__file__).parent.resolve()
root=Path(sys.argv[1]).resolve();spec=json.loads((here/'release-input.json').read_text())
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
service=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt'
assert spec['version_name']=='36.0.12' and spec['version_code']==100600+spec['rc_patch']==100612
assert sha(service)==spec['base_service_sha256'], 'Base service changed: re-review final .11; do not force apply'
assert sha(here/'combined372.patch')==spec['patch_sha256']
for target in spec['expected_changed_source_sha256']:
 if root/target!=service: assert not (root/target).exists(),f'New source already exists: {target}'
patch=(here/'combined372.patch').read_bytes()
subprocess.run(['patch','--batch','--forward','--dry-run','-p1'],input=patch,cwd=root,check=True)
subprocess.run(['patch','--batch','--forward','-p1'],input=patch,cwd=root,check=True)
for target,expected in spec['expected_changed_source_sha256'].items(): assert sha(root/target)==expected,target
print('NETWORK_372_SOURCE_OVERLAY_VERIFIED version=36.0.12 code=100612 compile=HOLD')
