from pathlib import Path
import sys,hashlib,shutil,json
R=Path('obhodus-launcher106')
F=Path('obhodus-unified110/fresh')
sys.path.insert(0,str(R.resolve()))
from apply_106 import assets
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
files=assets()
if len(sys.argv)==1:
 for path,name in files.items():
  if name.endswith('.png'):shutil.copyfile(F/name,Path('upstream')/path)
 source=(R/'verify_106.py').read_text()
 assert source.count("ROOT/'assets'/")==2
 (R/'verify_110.py').write_text(source.replace("ROOT/'assets'/","ROOT.parent/'obhodus-unified110'/'fresh'/"))
else:
 tmp,apk=map(Path,sys.argv[1:])
 d=Path('dist-awgrc')
 hd=tmp/'hd105-proof.json'
 icon=d/'launcher106-proof.json'
 qs=tmp/'qs107-proof.json'
 def read(p):return json.loads(p.read_text())
 def write(p,m):p.write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
 lc=read(icon);q=read(qs);h=read(hd)
 for v in (lc,q,h):
  v.update(version='1.1.0',version_code=101018,base='fe3134bd2cd57fae0641a2544358612356c0e3f5')
  assert v['apk_sha256']==sha(apk)
 lc.update(approved='02-fresh', vector=sha(F/'02-fresh.svg'),added={**lc['added'],**{str(k):sha(F/name) for k,name in files.items() if name.endswith('.png')}})
 write(icon,lc)
 q.update(approved_launcher_unchanged=False,no_vpn_service_or_manifest_change=False,launcher_source_and_compiled_proof_sha256=sha(icon))
 write(qs,q)
 root=Path('upstream/sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
 h.update(renderer_hd_sha256=sha(root/'FullPortal37.kt'),clock_sha256=sha(root/'RippleClock110.kt'),qs107_proof_sha256=sha(qs))
 write(hd,h)
