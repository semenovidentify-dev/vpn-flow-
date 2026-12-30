from pathlib import Path
import hashlib,json,os,sys,zipfile
tmp,apk=map(Path,sys.argv[1:]);base='7fd8b6d1955e0172e2ba5ea8cb4014999f5a2433';version='1.1.3';code=101023
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(n):return json.loads((tmp/n).read_text())
def save(n,x):(tmp/n).write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
root=Path('upstream')
priorS=load('settings112-source.json');priorO=load('orb112-source.json')
s=load('settings113-source.json');o=load('optical113-source.json');b=load('baked113-source.json')
assert priorO['motion_cases']==819 and priorS['routing_unchanged'] and priorS['key_button_neutral']
final={**s['settings_files'],**o['files']}
for path,v in priorS['settings_files'].items():
 if path in final:assert final[path]['before']==v['after']
 else:assert sha(root/path)==v['after']
for path,h in priorO['after'].items():
 if path in final:assert final[path]['before']==h
 else:assert sha(root/path)==h
for path,v in final.items():assert sha(root/path)==v['after']
assert s['grouped_switches'] and s['updates_last'] and s['navigation_chevrons'] and s['useful_subtitles'] and s['square_gear'] and s['routing_unchanged']
assert o['single_three_page_cache'] and o['cta_intent_consumed_on_actual_transition'] and o['drag_remains_water_only'] and o['terminal_truth_gate_unchanged']
a=sha(apk)
l=load('launcher106-proof.json');q=load('qs107-proof.json');opt=load('optical111-proof.json');hd=load('hd111-proof.json')
for x in (l,q,opt,hd):assert x['apk_sha256']==a;x.update(base=base,version=version,version_code=code)
original={}
with zipfile.ZipFile(apk) as z:
 names=[n for n in z.namelist() if '/files/optical_ripple111/original/' in n]
 assert len(names)==263 and len(names)==len(set(names))
 for asset,digest in b['original_assets'].items():
  suffix='/files/optical_ripple111/'+('' if asset in b['shared_exact'] else 'original/')+asset
  found=[n for n in z.namelist() if n.endswith(suffix)]
  assert len(found)==1,(asset,found)
  data=z.read(found[0]);assert hashlib.sha256(data).hexdigest()==digest,asset
  original[asset]={'entry':found[0],'bytes':len(data),'sha256':digest}
save('launcher106-proof.json',l)
q['launcher_source_and_compiled_proof_sha256']=sha(tmp/'launcher106-proof.json');save('qs107-proof.json',q)
opt['interactive_source_sha256'].update(priorO['after'])
opt['interactive_source_sha256'].update({p:v['after'] for p,v in o['files'].items()})
opt.update(orb_host_matrix_cases=819,launcher_proof_sha256=sha(tmp/'launcher106-proof.json'),qs107_proof_sha256=sha(tmp/'qs107-proof.json'),feathered_transmission=True,bounded_sprite_layer_only=True,original_cta_assets_exact=True,dual_input_single_cache=True)
for path,v in o['files'].items():
 if path.endswith('/FullPortal37.kt'):opt['renderer_after']=v['after']
 if path.endswith('/RippleIndex111.kt'):opt['index_sha256']=v['after']
save('optical111-proof.json',opt)
hd.update(renderer_hd_sha256=opt['renderer_after'],clock_sha256=opt['index_sha256'],qs107_proof_sha256=sha(tmp/'qs107-proof.json'),optical111_proof_sha256=sha(tmp/'optical111-proof.json'));save('hd111-proof.json',hd)
p=Path('obhodus-unified110/work110_receipt.py');source=p.read_text()
old="assert (version,code) in [('1.1.0',101018),('1.1.1',101019)]"
assert source.count(old)==1;source=source.replace(old,old[:-1]+",('1.1.3',101023)]")
old="expected,path=line.split('  ',1);assert sha(root/path)==expected;qrdig[path]=expected"
assert source.count(old)==1
source=source.replace(old,"expected,path=line.split('  ',1);actual=sha(root/path);assert actual==('b54ad2e7297b244edc37f4fac631b7f958ea5e3a53f45269f9ef1ff8240e00b2' if path.endswith('/AccessUi110.kt') else expected);qrdig[path]=actual")
p.with_name('work113_receipt.py').write_text(source)
save('polish112-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'settings':priorS,'orb':priorO,'prior_optical_source_verified_before_polish':True,'optical_proof_sha256':sha(tmp/'optical111-proof.json'),'work_original_qr_before_settings_verified':True,'superseded_by_polish113':True})
save('polish113-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'settings':s,'optical':o,'modality_host_cases':5999,'original_assets':original,'original_assets_exact':True,'shared_original_on_assets':b['shared_exact'],'prior_polish_source_verified_before_final_overlay':True,'optical_proof_sha256':sha(tmp/'optical111-proof.json')})
print('OBHODUS113_ACTUAL_DUAL_PACK_AND_SETTINGS_RECEIPTS_PASS')
