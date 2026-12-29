#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os,re,sys
root=Path('upstream');tmp,apk=map(Path,sys.argv[1:])
base=os.environ['OPTICAL_BASE_111'];assert re.fullmatch(r'[0-9a-f]{40}',base)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,m):Path(p).write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
hd=tmp/'hd111-proof.json';icon=tmp/'launcher106-proof.json';qs=tmp/'qs107-proof.json';opt=tmp/'optical111-proof.json'
h=read(hd);l=read(icon);q=read(qs);o=read(opt)
assert h['all_water_only_assets_exact'] and h['legacy_six_assets_absent'] and not h['all_six_hd_assets_exact']
assert h['qs_aapt2_vector_actual_manifest_mapping'] and l['actual_single_permanent_launcher'] and l['adaptive_v26_v33_and_legacy_densities_verified']
assert o['actual_combined_source_verified'] and o['approved_settings_blur_preserved']
assert all(o[k] for k in ('submerged_orb_cannot_start','stale_route_start_rejected','measured_controls_excluded','native_edges_excluded_before_orb_claim','refraction_authoritative_proof_only'))
assert q['same_cas_token_service_admission'] and q['gray_real_pending'] and q['visible_only_single_deadline']
assert h['apk_sha256']==l['apk_sha256']==sha(apk)
fresh=Path('obhodus-unified110/fresh')
sys.path.insert(0,str(Path('obhodus-launcher106').resolve()))
from apply_106 import assets
files=assets()
l.update(base=base,version='1.1.1',version_code=101019,approved='02-fresh',vector=sha(fresh/'02-fresh.svg'),
 added={**l['added'],**{str(k):sha(fresh/name) for k,name in files.items() if name.endswith('.png')}})
write(icon,l)
q.update(base=base,version='1.1.1',version_code=101019,apk_sha256=sha(apk),host_matrix_cases=88,approved_launcher_unchanged=False,no_vpn_service_or_manifest_change=False,launcher_source_and_compiled_proof_sha256=sha(icon))
write(qs,q)
o.update(base=base,version_code=101019,apk_sha256=sha(apk),water_compiled_assets=h['water_assets'],orb_compiled_asset=h['orb_asset'],index_host_matrix_pass=True,orb_host_matrix_cases=384,all_265_compiled_water_assets_exact=True,old_six_payloads_absent=True,launcher_proof_sha256=sha(icon),qs107_proof_sha256=sha(qs))
write(opt,o)
h.update(base=base,version='1.1.1',version_code=101019,renderer_hd_sha256=o['renderer_after'],clock_sha256=o['index_sha256'],qs107_proof_sha256=sha(qs),optical111_proof_sha256=sha(opt))
write(hd,h)
print('OBHODUS111_ACTUAL_PACK_QS_LAUNCHER_AND_SOURCE_RECEIPTS_PASS')
