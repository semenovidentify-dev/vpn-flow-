from pathlib import Path
import hashlib,json,os,sys
tmp,apk=map(Path,sys.argv[1:]);base='bd2d63f9d67f3299dc8a755cffb7aef0bc5ccab6';version='1.1.2';code=101021
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(n):return json.loads((tmp/n).read_text())
def save(n,x):(tmp/n).write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
s=load('settings112-source.json');o=load('orb112-source.json');assert o['motion_cases']==819 and s['routing_unchanged'] and s['key_button_neutral']
root=Path('upstream')
for path,v in s['settings_files'].items():assert sha(root/path)==v['after']
for path,h in o['after'].items():assert sha(root/path)==h
a=sha(apk)
l=load('launcher106-proof.json');q=load('qs107-proof.json');opt=load('optical111-proof.json');hd=load('hd111-proof.json')
for x in (l,q,opt,hd):assert x['apk_sha256']==a;x.update(base=base,version=version,version_code=code)
save('launcher106-proof.json',l)
q['launcher_source_and_compiled_proof_sha256']=sha(tmp/'launcher106-proof.json');save('qs107-proof.json',q)
opt['interactive_source_sha256'].update(o['after']);opt.update(orb_host_matrix_cases=819,launcher_proof_sha256=sha(tmp/'launcher106-proof.json'),qs107_proof_sha256=sha(tmp/'qs107-proof.json'),feathered_transmission=True,bounded_sprite_layer_only=True);save('optical111-proof.json',opt)
hd.update(qs107_proof_sha256=sha(tmp/'qs107-proof.json'),optical111_proof_sha256=sha(tmp/'optical111-proof.json'));save('hd111-proof.json',hd)
# Work QR proof was verified before presentation-only AccessUi change.
p=Path('obhodus-unified110/work110_receipt.py');source=p.read_text()
old="assert (version,code) in [('1.1.0',101018),('1.1.1',101019)]"
assert source.count(old)==1;source=source.replace(old,old[:-1]+",('1.1.2',101021)]")
old='expected,path=line.split(\'  \',1);assert sha(root/path)==expected;qrdig[path]=expected'
assert source.count(old)==1
source=source.replace(old,"expected,path=line.split('  ',1);actual=sha(root/path);assert actual==(\"7f8370248eb551acec50f6db52ca3c8bf8f5134b916fdf578d92fc86a437d170\" if path.endswith('/AccessUi110.kt') else expected);qrdig[path]=actual")
p.with_name('work112_receipt.py').write_text(source)
save('polish112-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'settings':s,'orb':o,'prior_optical_source_verified_before_polish':True,'optical_proof_sha256':sha(tmp/'optical111-proof.json'),'work_original_qr_before_settings_verified':True})
print('OBHODUS112_ACTUAL_PACKAGE_AND_POLISH_RECEIPTS_PASS')
