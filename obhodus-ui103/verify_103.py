#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,struct,sys,zipfile,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'obhodus-qs102'))
from package_qs102 import manifest_gate,locate_mapping
from apply_103 import validate_icon,A
def sha(data):return hashlib.sha256(data).hexdigest()
apk=Path(sys.argv[1]);dump=Path(sys.argv[2]);hd=Path(sys.argv[3]);ui=Path(sys.argv[4]);out=Path(sys.argv[5])
meta=json.loads(hd.read_text());cta=json.loads(ui.read_text())
assert cta['base']=='289daa78e81c223df1abb4febfffa9cc0f8267bc'
assert meta['renderer_hd_sha256']==cta['hd_renderer_unchanged_sha256']=='662da91d087ef1377f89b4921618d4d312a644787caac27e5a4f789a6ce02b4c'
rid,parse=manifest_gate(apk);entry,name=locate_mapping(dump,rid)
assert name=='drawable/obhodus_qs_lte_lab' and rid=='0x7f07006b',(name,rid)
source=ROOT/'obhodus_qs_lte_lab.xml'
approved=validate_icon(ROOT.parent/'obhodus-qs102/obhodus_qs_lte_lab.xml',source)
with zipfile.ZipFile(apk) as z:
 names=[n for n in z.namelist() if '/files/optical_ripple/' in n]
 assert len(names)==len(meta['assets'])==6
 for asset,info in meta['assets'].items():
  path=[n for n in names if n.endswith('/'+asset)]
  assert len(path)==1
  data=z.read(path[0])
  assert len(data)==info['bytes'] and sha(data)==info['sha256'] and path[0].endswith('.webp')
 binary=z.read(entry);v=parse(binary)
 assert v.tag=='vector' and len(v)==1 and v[0].tag=='group'
 assert v.get(A+'width')==v.get(A+'height')=='6145'
 assert v.get(A+'viewportWidth')==v.get(A+'viewportHeight')=='1103101952'
 g=v[0];assert len(g)==3 and [x.get(A+'pathData') for x in g]==[x.get(A+'pathData') for x in approved[0]]
 def f(value):
  try:
   n=int(value)
   return struct.unpack('<f',struct.pack('<I',n))[0] if n>10000 else float(n)
  except ValueError:return float(value)
 assert abs(f(g.get(A+'pivotX'))-12)<1e-5 and abs(f(g.get(A+'pivotY'))-12)<1e-5
 assert abs(f(g.get(A+'scaleX'))-1.11)<1e-5 and abs(f(g.get(A+'scaleY'))-1.11)<1e-5
 for i in range(2):
  assert abs(f(g[i].get(A+'strokeWidth'))-float(approved[0][i].get(A+'strokeWidth')))<1e-5
  assert abs(f(g[i].get(A+'strokeAlpha'))-float(approved[0][i].get(A+'strokeAlpha')))<1e-5
  assert g[i].get(A+'strokeColor') in ('4294967295','#FFFFFFFF','#ffffffff')
 assert g[2].get(A+'fillColor') in ('4294967295','#FFFFFFFF','#ffffffff')
 assert abs(f(g[2].get(A+'fillAlpha'))-1)<1e-5
 assert sha(source.read_bytes())==cta['icon_source_sha256']
 meta.update(base=cta['base'],version='1.0.3',version_code=101012,qs_source_sha256=cta['icon_source_sha256'],
   qs_resource_id=rid,qs_resource_name=name,qs_entry=entry,
   qs_binary_xml_sha256=sha(binary),apk_sha256=sha(apk.read_bytes()),
   qs_aapt2_vector_actual_manifest_mapping=True,all_six_hd_assets_exact=True,
   ui_stop_fixes_preserved=True,qs_scale=1.11,qs_strokes=[1.75,1.85],
   prior_hd102_proof_sha256='169380f1ca0e97af0ed90abd04309b281cbf1517ef754ca74a99bcdd6167cbe8',
   prior_hd102_apk_sha256='1351a5bf1cfc3a79bb0aa15bddc1da102391e34530e2b90b05dfa3c04199fc3c',
   ui103_proof_sha256=sha(ui.read_bytes()))
out.write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
print('OBHODUS103_SIX_HD_ASSETS_UNCHANGED_REAL_QS_SCALE_STROKES_MANIFEST_ID_PASS',rid,entry)
