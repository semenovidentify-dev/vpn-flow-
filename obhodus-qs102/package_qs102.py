#!/usr/bin/env python3
"""Change exactly one compiled binary XML resource in a verified unsigned APK.
The existing manifest/resource-table ID mapping, every other payload and 16K
layout are checked independently; never modify a signed package."""
from pathlib import Path
import copy,hashlib,json,re,runpy,struct,sys,zipfile,xml.etree.ElementTree as ET
from apply_qs102 import validate,A
ROOT=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(p):return sha(Path(p).read_bytes())
def locate_mapping(dump,rid):
 s=Path(dump).read_text()
 matches=list(re.finditer(r'(?m)^\s*resource\s+(0x[0-9a-fA-F]{8})\s+([^\n]+)',s))
 found=[i for i,x in enumerate(matches) if x.group(1).lower()==rid.lower()]
 assert len(found)==1,(rid,found)
 i=found[0];m=matches[i]
 body=s[m.start():matches[i+1].start() if i+1<len(matches) else len(s)]
 assert 'drawable/' in m.group(2),m.group(2)
 paths=set(re.findall(r'\bres/[A-Za-z0-9_.\-/]+\.xml\b',body))
 assert len(paths)==1,(m.group(2),paths)
 return next(iter(paths)),m.group(2).strip()
def manifest_gate(apk):
 old=sys.argv;sys.argv=['verify_single_qs372.py',str(apk)]
 try:env=runpy.run_path(str(ROOT.parent/'ghostlane-ui/awg-lab/network372/verify_single_qs372.py'))
 finally:sys.argv=old
 tile=env['t'];rid=tile.get(A+'icon')
 assert rid and re.fullmatch(r'@[0-9a-fA-F]{8}',rid),rid
 return '0x'+rid[1:],env['binary_manifest']
def main():
 mode=sys.argv[1]
 if mode=='replace':
  base=Path(sys.argv[2]);dump=Path(sys.argv[3]);newxml=Path(sys.argv[4]);out=Path(sys.argv[5]);proof=Path(sys.argv[6])
  rid,parse=manifest_gate(base);target,name=locate_mapping(dump,rid)
  approved=validate(ROOT/'obhodus_qs_lte_lab.xml')
  original=ET.parse(ROOT.parent/'ghostlane-ui/awg-lab/home369/ic_tile_obhodus_adaptive_369.xml').getroot()
  expected_old=[x.get(A+'pathData') for x in original]
  expected_new=[x.get(A+'pathData') for x in approved]
  new=newxml.read_bytes();compiled=parse(new)
  assert compiled.tag=='vector' and [x.get(A+'pathData') for x in compiled]==expected_new
  assert len(list(compiled))==3
  def f(value):
   try:
    n=int(value)
    return struct.unpack('<f',struct.pack('<I',n))[0] if n>10000 else float(n)
   except ValueError:return float(value)
  cp=list(compiled)
  for i in range(2):
   assert abs(f(cp[i].get(A+'strokeWidth'))-float(list(approved)[i].get(A+'strokeWidth')))<1e-5
   assert abs(f(cp[i].get(A+'strokeAlpha'))-float(list(approved)[i].get(A+'strokeAlpha')))<1e-5
   assert cp[i].get(A+'strokeColor') in ('4294967295','#FFFFFFFF','#ffffffff')
  assert cp[2].get(A+'fillColor') in ('4294967295','#FFFFFFFF','#ffffffff')
  assert abs(f(cp[2].get(A+'fillAlpha'))-1)<1e-5
  with zipfile.ZipFile(base) as old:
   assert old.testzip() is None and len(old.namelist())==len(set(old.namelist()))
   assert target in old.namelist()
   prior=old.read(target);prior_tree=parse(prior)
   assert prior_tree.tag=='vector' and [x.get(A+'pathData') for x in prior_tree]==expected_old
   # Literal width/height/viewport encodings must match the former 24dp icon.
   for attr in ('width','height','viewportWidth','viewportHeight'):
    assert prior_tree.get(A+attr)==compiled.get(A+attr),(attr,prior_tree.get(A+attr),compiled.get(A+attr))
   candidates=[]
   for n in old.namelist():
    if n.startswith('res/') and n.endswith('.xml'):
     b=old.read(n);q=expected_old[0]
     if q.encode() in b or q.encode('utf-16le') in b:candidates.append(n)
   assert candidates==[target],candidates
   assert sha(prior)!=sha(new)
   with zipfile.ZipFile(out,'w',allowZip64=True) as dst:
    dst.comment=old.comment
    for info in old.infolist():
     dst.writestr(copy.copy(info),new if info.filename==target else old.read(info.filename))
   p={'schema':1,'resource_id':rid,'resource_name':name,'entry':target,'old_xml_sha256':sha(prior),
      'compiled_xml_sha256':sha(new),'vector_source_sha256':file_sha(ROOT/'obhodus_qs_lte_lab.xml'),
      'manifest_sha256':sha(old.read('AndroidManifest.xml')),'resources_arsc_sha256':sha(old.read('resources.arsc')),
      'base_apk_sha256':file_sha(base),'base_entries':len(old.namelist()),'static_vector_layers':3,
      'rendering_scope':'resource-only AAPT2 compiled vector, no code/native change'}
  proof.write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
  print('QS102_EXACT_MANIFEST_RESOURCE_ID_OLD_VECTOR_NEW_AAPT2_XML_PASS',rid,target)
 elif mode=='verify':
  base=Path(sys.argv[2]);new=Path(sys.argv[3]);dump=Path(sys.argv[4]);proof=Path(sys.argv[5])
  p=json.loads(proof.read_text())
  rid,parse=manifest_gate(new);target,name=locate_mapping(dump,rid)
  assert rid==p['resource_id'] and target==p['entry'] and name==p['resource_name']
  with zipfile.ZipFile(base) as a,zipfile.ZipFile(new) as b:
   assert a.testzip() is None and b.testzip() is None
   assert len(a.namelist())==len(set(a.namelist()))==len(b.namelist())==len(set(b.namelist()))
   assert set(a.namelist())==set(b.namelist())
   changed=[n for n in a.namelist() if sha(a.read(n))!=sha(b.read(n))]
   assert changed==[target],changed
   assert sha(b.read(target))==p['compiled_xml_sha256'] and sha(a.read(target))==p['old_xml_sha256']
   assert sha(b.read('AndroidManifest.xml'))==p['manifest_sha256']
   assert sha(b.read('resources.arsc'))==p['resources_arsc_sha256']
   native=[n for n in b.namelist() if n.startswith('lib/') and n.endswith('.so')]
   assert len(native)==10 and all(n.startswith('lib/arm64-v8a/') for n in native)
   for n in native:
    x=b.read(n);assert x[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',x,18)[0]==183
    ph=struct.unpack_from('<Q',x,32)[0];sz,num=struct.unpack_from('<HH',x,54)
    assert all(struct.unpack_from('<Q',x,ph+i*sz+48)[0]>=16384 for i in range(num) if struct.unpack_from('<I',x,ph+i*sz)[0]==1)
   p.update(final_apk_sha256=file_sha(new),unchanged_entries=len(a.namelist())-1,native_identical=10,
            manifest_identical=True,resources_arsc_identical=True,all_dex_identical=True)
  proof.write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
  print('QS102_ONLY_ONE_COMPILED_XML_CHANGED_ALL_OTHER_PAYLOADS_IDENTICAL_ARM64_16K_PASS',target)
 else:raise SystemExit('replace or verify')
if __name__=='__main__':main()
