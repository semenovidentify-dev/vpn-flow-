#!/usr/bin/env python3
"""Verify approved launcher actual compiled app manifest and resource table, not a filename guess."""
from pathlib import Path
import hashlib,io,json,re,runpy,struct,sys,zipfile,xml.etree.ElementTree as ET
from PIL import Image,ImageChops
from apply_106 import ROOT,BASE,N,DENSITIES,launch_gate,assets,sha
apk,dump,source,hd,out=map(Path,sys.argv[1:])
old=sys.argv;sys.argv=['verify_single_qs372.py',str(apk)]
try: env=runpy.run_path(str(ROOT.parent/'ghostlane-ui/awg-lab/network372/verify_single_qs372.py'))
finally: sys.argv=old
parse=env['binary_manifest']
m=launch_gate(env['manifest'])
s=dump.read_text()
matches=list(re.finditer(r'(?m)^\s*resource\s+(0x[0-9a-fA-F]{8})\s+([^\n]+)',s))
assert matches
def locate(name):
 found=[i for i,x in enumerate(matches) if x.group(2).strip()==f'drawable/{name}']
 assert len(found)==1,(name,found)
 i=found[0];x=matches[i]
 body=s[x.start():matches[i+1].start() if i+1<len(matches) else len(s)]
 # Each resource config line maps to its actual compiled path, even if aapt2 renames the file.
 rows={}
 for config,file in re.findall(r'(?m)^\s*\(([^)]*)\)\s+.*?\b(res/[A-Za-z0-9_.\-/]+\.(?:png|xml))\b',body):
  assert config not in rows,(name,config,rows)
  rows[config]=file
 assert rows,(name,body)
 return '@'+x.group(1)[2:],rows
def decode_float(value):
 n=int(value)
 return struct.unpack('<f',struct.pack('<I',n))[0] if n>10000 else float(n)
def compare_png(z,path,src,size):
 a=Image.open(io.BytesIO(z.read(path))).convert('RGBA')
 b=Image.open(src).convert('RGBA')
 assert a.size==b.size==(size,size),(path,a.size,b.size,size)
 assert a.getchannel('A').tobytes()==b.getchannel('A').tobytes(),path
 # Invisible fully-transparent RGB may be normalized by AAPT2. Visible pixels must match exactly.
 mask=b.getchannel('A').point(lambda x:255 if x else 0)
 for channel in ('R','G','B'):
  assert ImageChops.multiply(ImageChops.difference(a.getchannel(channel),b.getchannel(channel)),mask).getbbox() is None,(path,channel)
 return hashlib.sha256(z.read(path)).hexdigest()
assert 'seasonal_launcher_' not in s and 'seasonal_normal_enabled_347' not in s and 'seasonal_holiday_enabled_347' not in s and 'seasonal_supported_347' not in s
files=assets(); result={}
with zipfile.ZipFile(apk) as z:
 assert not any('seasonal_launcher_' in n for n in z.namelist())
 bgid,bg=locate('vpnflow_launcher_bg');fgid,fg=locate('vpnflow_launcher_fg');moid,mo=locate('obhodus_monochrome')
 for name,rows,src in (('background',bg,'adaptive-background.png'),('foreground',fg,'adaptive-foreground.png')):
  assert len(rows)==1 and any('xxxhdpi' in k for k in rows),(name,rows)
  path=next(iter(rows.values()));result[name]={'entry':path,'compiled_sha256':compare_png(z,path,ROOT/'assets'/src,432),'source_sha256':sha(ROOT/'assets'/src)}
 assert len(mo)==1
 path=next(iter(mo.values()));vec=parse(z.read(path));original=ET.parse(ROOT/'assets/adaptive-monochrome.xml').getroot()
 assert vec.tag=='vector' and len(vec)==1 and vec[0].tag=='group' and len(vec[0])==2
 assert [x.get(N+'pathData') for x in vec[0]]==[x.get(N+'pathData') for x in original[0]]
 for attr in ('translateX','translateY','scaleX','scaleY'):
  assert abs(decode_float(vec[0].get(N+attr))-float(original[0].get(N+attr)))<1e-4
 for i in range(2):
  assert abs(decode_float(vec[0][i].get(N+'strokeWidth'))-float(original[0][i].get(N+'strokeWidth')))<1e-5
  assert vec[0][i].get(N+'strokeColor') in ('4294967295','#FFFFFFFF','#ffffffff')
 result['monochrome']={'entry':path,'compiled_sha256':hashlib.sha256(z.read(path)).hexdigest(),'source_sha256':sha(ROOT/'assets/adaptive-monochrome.xml')}
 for suffix,shape,attr in (('','square','icon'),('_round','round','roundIcon')):
  rid,rows=locate('vpnflow_launcher'+suffix)
  assert m.get(N+attr)==rid,(attr,m.get(N+attr),rid)
  assert len(rows)==7,(shape,rows)
  content={}
  for density,size in DENSITIES.items():
   matching=[file for config,file in rows.items() if config==density or config==density+'-v4']
   assert len(matching)==1,(shape,density,rows)
   path=matching[0];src=ROOT/'assets'/f'legacy-density/{density}/legacy-{shape}.png'
   content[density]={'entry':path,'compiled_sha256':compare_png(z,path,src,size),'source_sha256':sha(src)}
  for api in (26,33):
   matching=[file for config,file in rows.items() if 'anydpi' in config and f'v{api}' in config]
   assert len(matching)==1,(shape,api,rows)
   path=matching[0];tree=parse(z.read(path))
   assert tree.tag=='adaptive-icon'
   assert [(c.tag,c.get(N+'drawable')) for c in tree]==[('background',bgid),('foreground',fgid)]+([('monochrome',moid)] if api==33 else [])
   content[f'api{api}']={'entry':path,'compiled_sha256':hashlib.sha256(z.read(path)).hexdigest()}
  result[shape]={'resource_id':rid,'configs':content}
proof=json.loads(source.read_text());prior=json.loads(hd.read_text())
assert proof['base']==BASE and proof['version_code']==101015 and proof['one_permanent_launcher']
assert prior['all_six_hd_assets_exact'] and prior['qs_aapt2_vector_actual_manifest_mapping']
prior.update(base=BASE,version='1.0.6',version_code=101015,prior_hd105_proof_sha256='12f425dcdafc7106a9723ffb0e06c51874c443224e17dc339aec7f483b9629e8',launcher106_source_sha256=sha(source))
hd.write_text(json.dumps(prior,sort_keys=True,indent=2)+'\n')
proof.update(compiled=result,actual_single_permanent_launcher=True,actual_seasonal_manifest_and_resources_absent=True,adaptive_v26_v33_and_legacy_densities_verified=True,apk_sha256=sha(apk),hd_qs_gate_sha256=sha(hd))
out.write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
print('OBHODUS106_ACTUAL_MANIFEST_SINGLE_LAUNCHER_ALL_14_PNG_XML_VARIANTS_AND_MONOCHROME_PASS')
