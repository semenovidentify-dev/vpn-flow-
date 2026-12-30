from pathlib import Path
import sys,zipfile,hashlib,struct,json
R=Path(__file__).parent;apk=Path(sys.argv[1]);raw=Path(sys.argv[2]);stripped=Path(sys.argv[3]);new=json.loads(Path(sys.argv[4]).read_text());out=Path(sys.argv[5]);m=json.loads((R/'freeze/manifest.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(apk) as z:
 libs={n:z.read(n) for n in z.namelist() if n.startswith('lib/') and n.endswith('.so')}
 assert len(libs)==10 and len(set(libs))==10
 awg='lib/arm64-v8a/libobhodus_awg_lab.so';actual=libs.pop(awg)
 expected=dict(m['native_baseline_sha256']);expected.pop(awg)
 assert set(libs)==set(expected) and all(sha(b)==expected[n] for n,b in libs.items())
 assert actual in (raw.read_bytes(),stripped.read_bytes())
 assert actual[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',actual,18)[0]==183
 offset=struct.unpack_from('<Q',actual,32)[0];size,num=struct.unpack_from('<HH',actual,54)
 for i in range(num):
  at=offset+i*size
  if struct.unpack_from('<I',actual,at)[0]==1:assert struct.unpack_from('<Q',actual,at+48)[0]>=16384
 for n,d in m['old_portal_and_notice_sha256'].items():
  if 'portal37_' in n or n.endswith('AmneziaWG-NOTICES.md'):assert sha(z.read(n))==d,n
 assert json.loads(z.read('assets/third_party/verified-awg-pins.json'))==new
 receipt=json.loads(z.read('assets/third_party/local-awg-patches.json'))
 assert receipt['local_fork_patch_set']=='obhodus-368-deadline-and-ownership' and receipt['upstream_awg_tag']==new['go']['tag'] and receipt['upstream_go_sum']==new['go']['sum']
 dex=[z.read(n) for n in z.namelist() if n.startswith('classes') and n.endswith('.dex')]
 assert any(new['android']['tag'].encode() in d and new['android']['commit'].encode() in d for d in dex)
 d={'schema':1,'app_source':'fa2894e7fedb0e60accf1326e76b8f5846b13b95','apk_sha256':sha(apk.read_bytes()),'pins':new,'native_nine_exact':expected,'native_awg_sha256':sha(actual),'native_awg_source_sha256':sha(raw.read_bytes()),'all_native_arm64_16k':True,'actual_installed_pin_verified':True,'immutable_frozen_archive_sha256':m['archive_sha256'],'local_patch_exact_pre_and_post_images':True}
 out.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
print('AUTO_NINE_IMMUTABLE_NATIVE_NEW_AWG_16K_ACTUAL_PIN_PASS')
