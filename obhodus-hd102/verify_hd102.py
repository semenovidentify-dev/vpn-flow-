#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,struct,sys,zipfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'obhodus-qs102'))
from package_qs102 import manifest_gate,locate_mapping
from apply_qs102 import validate,A
def sha(data):return hashlib.sha256(data).hexdigest()
apk=Path(sys.argv[1]);dump=Path(sys.argv[2]);receipt=Path(sys.argv[3])
meta=json.loads(receipt.read_text())
assert meta['base']=='5608a155f4d64f5f635326de3e94fe8c95d024e3'
rid,parse=manifest_gate(apk);entry,name=locate_mapping(dump,rid)
assert name=='drawable/obhodus_qs_lte_lab',name
source=ROOT.parent/'obhodus-qs102/obhodus_qs_lte_lab.xml'
approved=validate(source)
with zipfile.ZipFile(apk) as z:
 names=[n for n in z.namelist() if '/files/optical_ripple/' in n]
 assert len(names)==len(meta['assets'])==6
 for asset,info in meta['assets'].items():
  path=[n for n in names if n.endswith('/'+asset)]
  assert len(path)==1
  data=z.read(path[0])
  assert len(data)==info['bytes'] and sha(data)==info['sha256'] and path[0].endswith('.webp')
 binary=z.read(entry);v=parse(binary)
 assert v.tag=='vector' and [x.get(A+'pathData') for x in v]==[x.get(A+'pathData') for x in approved]
 assert len(list(v))==3 and v.get(A+'width')==v.get(A+'height')=='6145'
 assert v.get(A+'viewportWidth')==v.get(A+'viewportHeight')=='1103101952'
 def f(value):
  try:
   n=int(value)
   return struct.unpack('<f',struct.pack('<I',n))[0] if n>10000 else float(n)
  except ValueError:return float(value)
 for i in range(2):
  assert abs(f(list(v)[i].get(A+'strokeWidth'))-float(list(approved)[i].get(A+'strokeWidth')))<1e-5
  assert abs(f(list(v)[i].get(A+'strokeAlpha'))-float(list(approved)[i].get(A+'strokeAlpha')))<1e-5
  assert list(v)[i].get(A+'strokeColor') in ('4294967295','#FFFFFFFF','#ffffffff')
 assert list(v)[2].get(A+'fillColor') in ('4294967295','#FFFFFFFF','#ffffffff')
 assert abs(f(list(v)[2].get(A+'fillAlpha'))-1)<1e-5
 meta.update(qs_resource_id=rid,qs_resource_name=name,qs_entry=entry,
   qs_binary_xml_sha256=sha(binary),apk_sha256=sha(apk.read_bytes()),
   qs_aapt2_vector_actual_manifest_mapping=True,all_six_hd_assets_exact=True,
   ui_stop_fixes_preserved=True)
 assert sha(source.read_bytes())==meta['qs_source_sha256']
receipt.write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
print('HD102_APK_EXACT_SIX_HD_TEXTURES_AND_REAL_QS_VECTOR_RESOURCE_PASS',rid,entry)
