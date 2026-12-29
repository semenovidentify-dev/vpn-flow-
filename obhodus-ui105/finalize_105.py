#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
proof=Path(sys.argv[1]);ui=Path(sys.argv[2])
m=json.loads(proof.read_text());u=json.loads(ui.read_text())
assert m['all_six_hd_assets_exact'] and m['qs_aapt2_vector_actual_manifest_mapping']
assert m['renderer_hd_sha256']==u['before']['sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt']
assert m['qs_source_sha256']==u['before']['androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml']
assert u['only_one_color_literal_changed'] and u['outline_after_argb']=='FFCED5D1' and u['connection_card_titles_shortened']
m.update(base=u['base'],version='1.0.5',version_code=101014,
 prior_hd104_proof_sha256='fca9730f2bf1b4ec226c33692bd147540fd6fdc4d65fd8937771c2d51cf98dff',
 prior_hd104_apk_sha256='0cc53b93bbd0c3e18812ff6cf8a34294db6ad449ffe16c1d157835811b5130b4',
 ui105_proof_sha256=hashlib.sha256(ui.read_bytes()).hexdigest(),
 hd_and_qs_unchanged_source=True)
proof.write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
print('OBHODUS105_UNCHANGED_HD_QS_AND_TONE_TITLES_RECEIPT_PASS')
