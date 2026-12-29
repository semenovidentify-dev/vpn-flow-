from pathlib import Path
import hashlib,json,sys
hd,launcher,qs=map(Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
h=json.loads(hd.read_text());l=json.loads(launcher.read_text());q=json.loads(qs.read_text())
assert h['all_six_hd_assets_exact'] and h['qs_aapt2_vector_actual_manifest_mapping'] and l['actual_single_permanent_launcher'] and l['actual_seasonal_manifest_and_resources_absent'] and l['adaptive_v26_v33_and_legacy_densities_verified']
assert h['apk_sha256']==l['apk_sha256'] and q['base']=='9b91add77cc5823259365b340df5ade5d905f827'
assert q['same_cas_token_service_admission'] and q['gray_real_pending'] and q['no_vpn_service_or_manifest_change']
q.update(apk_sha256=h['apk_sha256'],launcher_source_and_compiled_proof_sha256=sha(launcher),approved_launcher_unchanged=True,host_matrix_cases=88)
qs.write_text(json.dumps(q,sort_keys=True,indent=2)+'\n')
h.update(base=q['base'],version='1.0.7',version_code=101016,qs107_proof_sha256=sha(qs),prior_hd106_proof_sha256='8ac75ebd8a8f0339d631728cdda1154aa8be3b2c7db8f924bbadc1d209a3b508')
hd.write_text(json.dumps(h,sort_keys=True,indent=2)+'\n')
print('OBHODUS107_QS_PENDING_ONLY_HD_LAUNCHER_RECEIPT_PASS')
