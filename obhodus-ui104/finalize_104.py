#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
proof=Path(sys.argv[1]);ui=Path(sys.argv[2])
m=json.loads(proof.read_text());u=json.loads(ui.read_text())
assert m['all_six_hd_assets_exact'] and m['qs_aapt2_vector_actual_manifest_mapping']
assert m['renderer_hd_sha256']==u['before']['sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/FullPortal37.kt']
assert m['qs_source_sha256']==u['before']['androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml']
assert u['wifi_success_message_removed'] and u['wifi_errors_and_active_warning_retained']
m.update(base=u['base'],version='1.0.4',version_code=101013,
 prior_hd103_proof_sha256='d6cccb5a53a8c33300dd56dcfb48ffec560c49478a1e5af4184b809d4ab5a5d7',
 prior_hd103_apk_sha256='f7f57028ac2f9f71125c454ca2ec11fc84a47eef9a921440f4e1490ca44c0a66',
 ui104_proof_sha256=hashlib.sha256(ui.read_bytes()).hexdigest(),
 hd_and_qs_unchanged_source=True)
proof.write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
print('OBHODUS104_EXACT_UNCHANGED_HD_QS_AND_UI_SOURCE_RECEIPT_PASS')
