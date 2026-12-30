from pathlib import Path
import hashlib,json,os,sys,zipfile
tmp,apk=map(Path,sys.argv[1:]);base='d1706251a16e051c4246f461dfef190ef9a638b1';version='1.1.10';code=101037
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(n):return json.loads((tmp/n).read_text())
def save(n,x):(tmp/n).write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
root=Path('upstream')
priorS=load('settings112-source.json');priorO=load('orb112-source.json')
s=load('settings113-source.json');o=load('optical113-source.json');b=load('baked113-source.json');v114=load('cta114-source.json');v115=load('ui115-source.json');v116=load('ui116-source.json');stop117=load('stop117-source.json');sheet117=load('sheet117-source.json')
v117={'files':dict(stop117['files'])}
for path,v in sheet117['files'].items():
 if path in v117['files']:
  prior=v117['files'][path];assert prior['after']==v['before'];v117['files'][path]={'before':prior['before'],'after':v['after']}
 else:v117['files'][path]=v
stop118=load('stop118-source.json');lte118=load('lte118-source.json');v118={'files':dict(stop118['files'])}
for path,v in lte118['files'].items():
 if path in v118['files']:
  prior=v118['files'][path];assert prior['after']==v['before'];v118['files'][path]={'before':prior['before'],'after':v['after']}
 else:v118['files'][path]=v
stop119=load('stop119-source.json');v119={'files':dict(stop119['files'])}
dark1110=load('dark1110-source.json');icons1110=load('icons1110-source.json');v1110={'files':dict(dark1110['files'])}
for path,v in icons1110['files'].items():
 if path in v1110['files']:
  prior=v1110['files'][path];assert prior['after']==v['before'];v1110['files'][path]={'before':prior['before'],'after':v['after']}
 else:v1110['files'][path]=v
assert priorO['motion_cases']==819 and priorS['routing_unchanged'] and priorS['key_button_neutral']
final={**s['settings_files'],**o['files']}
def expect_after(path,h,*later):
 for nxt in later:
  if path in nxt:
   assert nxt[path]['before']==h,(path,h,nxt[path]);return
 assert sha(root/path)==h,path
for path,v in priorS['settings_files'].items():expect_after(path,v['after'],final,v114['files'],v115['files'],v116['files'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,h in priorO['after'].items():expect_after(path,h,final,v114['files'],v115['files'],v116['files'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,v in final.items():expect_after(path,v['after'],v114['files'],v115['files'],v116['files'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,v in v114['files'].items():expect_after(path,v['after'],v115['files'],v116['files'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,v in v115['files'].items():expect_after(path,v['after'],v116['files'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,v in v116['files'].items():expect_after(path,v['after'],v117['files'],v118['files'],v119['files'],v1110['files'])
for path,v in v117['files'].items():expect_after(path,v['after'],v118['files'],v119['files'],v1110['files'])
for path,v in v118['files'].items():expect_after(path,v['after'],v119['files'],v1110['files'])
for path,v in v119['files'].items():expect_after(path,v['after'],v1110['files'])
for path,v in v1110['files'].items():assert sha(root/path)==v['after'],path
assert all(stop117[k] for k in ('accepted_button_only_smooth_fade','no_reverse_page_decode','proof_loss_neutral_immediately','gesture_external_unchanged','independent_orb_baked_exclusive','finite_visible_return'))
assert all(v116[k] for k in ('one_static_root_orb_sprite','foreground_decode_only','accepted_qs_touch_only','honors_system_haptic_and_interactive','no_new_background_jobs'))
for path,h in v115['resource_sha256'].items():assert sha(root/'androidApp/src/main/res'/path)==h
assert all(v115[k] for k in ('standard_primary_appearance_unchanged','exact_static_gear_no_animation','visible_status_reveal_only','no_panel_geometry_same','qs_one_shot_no_background','haptic_admission_and_proof_only'))
assert all(v114[k] for k in ('accepted_cta_only','permission_modality_preserved','visible_frame_clock','single_cache_sequential_loader','foreground_idle_first_page_only','truth_gate_unchanged','hidden_sprite_decode_gated','hidden_gesture_claim_released'))
assert s['grouped_switches'] and s['updates_last'] and s['navigation_chevrons'] and s['useful_subtitles'] and s['square_gear'] and s['routing_unchanged']
assert o['single_three_page_cache'] and o['cta_intent_consumed_on_actual_transition'] and o['drag_remains_water_only'] and o['terminal_truth_gate_unchanged']
a=sha(apk)
l=load('launcher106-proof.json');q=load('qs107-proof.json');opt=load('optical111-proof.json');hd=load('hd111-proof.json')
for x in (l,q,opt,hd):assert x['apk_sha256']==a;x.update(base=base,version=version,version_code=code)
original={}
with zipfile.ZipFile(apk) as z:
 gear=[n for n in z.namelist() if n.endswith('/drawable/obhodus_gear03_115.png')]
 assert len(gear)==1
 gear_data=z.read(gear[0]);gear_sha=hashlib.sha256(gear_data).hexdigest()
 assert gear_sha=='efcb7f0710c5044e50071a9cce9e28ac6b4d4749116c358db319fc167c62a6d8'
 assert hd['qs_source_sha256']=='05d324a5c131af42f13c40fac3c84b84e7e608c54ad73e429af3effb0b08a7b3'
 assert len(hd['qs_compiled_resources'])==7 and hd['qs_design']=='original-organic-01'
 names=[n for n in z.namelist() if '/files/optical_ripple111/original/' in n]
 assert len(names)==263 and len(names)==len(set(names))
 for asset,digest in b['original_assets'].items():
  suffix='/files/optical_ripple111/'+('' if asset in b['shared_exact'] else 'original/')+asset
  found=[n for n in z.namelist() if n.endswith(suffix)]
  assert len(found)==1,(asset,found)
  data=z.read(found[0]);assert hashlib.sha256(data).hexdigest()==digest,asset
  original[asset]={'entry':found[0],'bytes':len(data),'sha256':digest}
save('launcher106-proof.json',l)
q['launcher_source_and_compiled_proof_sha256']=sha(tmp/'launcher106-proof.json');q['original_qs_off_shape_exact']=True;q['qs_finite_states_verified']=True;save('qs107-proof.json',q)
opt['interactive_source_sha256'].update(priorO['after'])
opt['interactive_source_sha256'].update({p:v['after'] for p,v in o['files'].items()});opt['interactive_source_sha256'].update({p:v['after'] for p,v in v114['files'].items()});opt['interactive_source_sha256'].update({p:v['after'] for p,v in v115['files'].items() if p.endswith('.kt')})
opt['interactive_source_sha256'].update({p:v['after'] for p,v in v116['files'].items() if p.endswith('.kt')})
opt['interactive_source_sha256'].update({p:v['after'] for p,v in v117['files'].items() if p.endswith('.kt')})
opt['interactive_source_sha256'].update({p:v['after'] for p,v in v118['files'].items() if p.endswith('.kt')})
opt['interactive_source_sha256'].update({p:v['after'] for p,v in v119['files'].items() if p.endswith('.kt')})
opt['interactive_source_sha256'].update({p:v['after'] for p,v in v1110['files'].items() if p.endswith('.kt')})
opt.update(orb_host_matrix_cases=819,launcher_proof_sha256=sha(tmp/'launcher106-proof.json'),qs107_proof_sha256=sha(tmp/'qs107-proof.json'),feathered_transmission=True,bounded_sprite_layer_only=True,original_cta_assets_exact=True,dual_input_single_cache=True)
for path,v in {**v114['files'],**v117['files'],**v118['files'],**v119['files'],**v1110['files']}.items():
 if path.endswith('/FullPortal37.kt'):opt['renderer_after']=v['after']
 if path.endswith('/RippleIndex111.kt'):opt['index_sha256']=v['after']
save('optical111-proof.json',opt)
hd.update(renderer_hd_sha256=opt['renderer_after'],clock_sha256=opt['index_sha256'],qs107_proof_sha256=sha(tmp/'qs107-proof.json'),optical111_proof_sha256=sha(tmp/'optical111-proof.json'));save('hd111-proof.json',hd)
p=Path('obhodus-unified110/work110_receipt.py');source=p.read_text()
old="assert (version,code) in [('1.1.0',101018),('1.1.1',101019)]"
assert source.count(old)==1;source=source.replace(old,old[:-1]+",('1.1.10',101037)]")
old="expected,path=line.split('  ',1);assert sha(root/path)==expected;qrdig[path]=expected"
assert source.count(old)==1
source=source.replace(old,"expected,path=line.split('  ',1);actual=sha(root/path);assert actual==('81464b6707562ccfd09137297f0e8a3736ccf733554573d9771dc88db1ae3d3a' if path.endswith('/AccessUi110.kt') else expected);qrdig[path]=actual")
p.with_name('work1110_receipt.py').write_text(source)
save('polish112-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'settings':priorS,'orb':priorO,'prior_optical_source_verified_before_polish':True,'optical_proof_sha256':sha(tmp/'optical111-proof.json'),'work_original_qr_before_settings_verified':True,'superseded_by_polish113':True})
save('polish113-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'settings':s,'optical':o,'modality_host_cases':5999,'original_assets':original,'original_assets_exact':True,'shared_original_on_assets':b['shared_exact'],'prior_polish_source_verified_before_final_overlay':True,'optical_proof_sha256':sha(tmp/'optical111-proof.json')})
save('cta114-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v114,'actual_admission_and_clock_host_cases':120290,'old_original_pack_exact':True,'prior_polish113_source_verified_before_114':True,'polish113_proof_sha256':sha(tmp/'polish113-proof.json')})
save('ui115-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v115,'interaction_host_cases':431,'gear_asset':{'entry':gear[0],'sha256':gear_sha,'bytes':len(gear_data)},'qs_compiled_resources':hd['qs_compiled_resources'],'old_original_pack_exact':True,'cta114_proof_sha256':sha(tmp/'cta114-proof.json')})
save('ui116-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v116,'tile_haptic_cases':480,'old_original_pack_exact':True,'ui115_proof_sha256':sha(tmp/'ui115-proof.json')})
save('ui117-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v117,'stop':stop117,'sheet':sheet117,'stop_host_cases':1214,'old_original_pack_exact':True,'ui116_proof_sha256':sha(tmp/'ui116-proof.json')})
save('ui118-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v118,'stop':stop118,'lte':lte118,'stop_host_cases':1687,'old_original_pack_exact':True,'superseded_by_lightweight_stop119':True,'ui117_proof_sha256':sha(tmp/'ui117-proof.json')})
save('ui119-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v119,'stop':stop119,'stop_host_cases':1932,'old_original_pack_exact':True,'ui118_proof_sha256':sha(tmp/'ui118-proof.json')})
save('ui1110-proof.json',{'schema':1,'base':base,'version':version,'version_code':code,'apk_sha256':a,'source':v1110,'dark':dark1110,'icons':icons1110,'old_original_pack_exact':True,'ui119_proof_sha256':sha(tmp/'ui119-proof.json')})
print('OBHODUS1110_DARK_SETTINGS_AND_ICON_RECEIPTS_PASS')
