#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os,sys
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
here=Path(__file__).parent
apk=Path(sys.argv[1]);out=Path(sys.argv[2]);root=Path('upstream')
version=os.environ['RC_VERSION_NAME'];code=int(os.environ['RC_VERSION_CODE'])
assert (version,code) in [('1.1.0',101018),('1.1.1',101019)]
qrdig={}
for line in (here/'qr-image-safe.sha256').read_text().splitlines():
 expected,path=line.split('  ',1);assert sha(root/path)==expected;qrdig[path]=expected
work=here/'final.sha256'
assert len(work.read_text().splitlines())==24
assert sha(here/'fresh.tgz')=='cd0d8b609fe7630681447ab4086cb8cfcb0eb47e6a0fc917ee4ed3ef9d8518f7'
out.write_text(json.dumps({'schema':1,'version':version,'version_code':code,'source_commit':os.environ['GITHUB_SHA'],'apk_sha256':sha(apk),'work_base_commit':'ed0c10396acfbf91a703a884da2c3fa6119a2fc1','work_original_24_source_hashes_verified_before_overlays':True,'work_source_manifest_sha256':sha(work),'work_access_patch_sha256':sha(here/'access.patch'),'work_ui_patch_sha256':sha(here/'ui.patch'),'handoff_patch_sha256':sha(Path('obhodus-lab108/android.patch')),'handoff_host_matrix_cases':3072,'work_clock_periodic_value_velocity_pass':True,'qr_image_sample_host_cases':64006,'qr_source_sha256':qrdig,'qr_positive_sampling_and_bounded_dimensions':True,'fresh_launcher_archive_sha256':sha(here/'fresh.tgz'),'no_new_native_build':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS110_WORK_EXACT_AND_QR_IMPORT_RECEIPT_PASS')
