"""Verify actual compiled drawable/AVD resource mappings and finite animator XML."""
from pathlib import Path
import hashlib,re,struct,xml.etree.ElementTree as ET
A='{http://schemas.android.com/apk/res/android}'
R=Path(__file__).parent/'res'
def sha(b):return hashlib.sha256(b).hexdigest()
def mapping(dump,name):
 s=Path(dump).read_text();rows=list(re.finditer(r'(?m)^\s*resource\s+(0x[0-9a-fA-F]{8})\s+([^\n]+)',s))
 found=[i for i,x in enumerate(rows) if x.group(2).strip()==name or x.group(2).strip().endswith(':'+name)]
 assert len(found)==1,(name,len(found))
 i=found[0];m=rows[i];body=s[m.start():rows[i+1].start() if i+1<len(rows) else len(s)]
 paths=set(re.findall(r'\bres/[A-Za-z0-9_.\-/]+\.xml\b',body));assert len(paths)==1,(name,paths)
 return m.group(1).lower(),next(iter(paths))
def number(v):
 try:
  n=int(v);return struct.unpack('<f',struct.pack('<I',n))[0] if n>10000 else float(n)
 except ValueError:return float(v)
def verify(z,dump,parse,manifest_rid,manifest_entry):
 names=['drawable/obhodus_qs_lte_lab','drawable/obhodus_qs_pending115','drawable/obhodus_qs_on115','drawable/obhodus_qs_pending_motion115','drawable/obhodus_qs_on_motion115','animator/obhodus_qs_arc115','animator/obhodus_qs_pulse115']
 data={};trees={}
 for name in names:
  rid,entry=mapping(dump,name);raw=z.read(entry);trees[name]=parse(raw);data[name]={'resource_id':rid,'entry':entry,'sha256':sha(raw),'source_sha256':sha((R/(name+'.xml')).read_bytes())}
 assert data[names[0]]['resource_id']==manifest_rid.lower() and data[names[0]]['entry']==manifest_entry
 for name in names[:3]:
  tree=trees[name];wanted=ET.parse(R/(name+'.xml')).getroot()
  assert tree.tag==wanted.tag=='vector'
  assert tree.get(A+'width')==tree.get(A+'height')=='6145' and number(tree.get(A+'viewportWidth'))==number(tree.get(A+'viewportHeight'))==24
  outer=list(tree);assert len(outer)==1 and outer[0].tag=='group'
  assert abs(number(outer[0].get(A+'scaleX'))-1.11)<1e-5 and abs(number(outer[0].get(A+'scaleY'))-1.11)<1e-5
  actual_paths=list(tree.iter('path'));expected_paths=list(wanted.iter('path'));assert len(actual_paths)==len(expected_paths)
  for a,b in zip(actual_paths,expected_paths):
   assert a.get(A+'pathData')==b.get(A+'pathData')
   if A+'strokeWidth' in b.attrib:
    assert abs(number(a.get(A+'strokeWidth'))-float(b.get(A+'strokeWidth')))<1e-5
    assert a.get(A+'strokeColor') in ('4294967295','#FFFFFFFF','#ffffffff')
    assert abs(number(a.get(A+'strokeAlpha'))-float(b.get(A+'strokeAlpha')))<1e-5
   if A+'name' in b.attrib:assert a.get(A+'name')==b.get(A+'name')
  if name.endswith('on115'):
   group=outer[0][0];assert group.tag=='group' and group.get(A+'name')=='rings' and abs(number(group.get(A+'pivotX'))-12)<1e-5 and abs(number(group.get(A+'pivotY'))-12)<1e-5
   assert len(group)==2 and len(outer[0])==2 and outer[0][1].tag=='path'
  if name.endswith('pending115'):
   assert len(outer[0])==2 and abs(number(outer[0][0].get(A+'trimPathEnd'))-.82)<1e-5
 for avd,vector,anim,target in [(names[3],names[1],names[5],'arc'),(names[4],names[2],names[6],'rings')]:
  t=trees[avd];assert t.tag=='animated-vector' and t.get(A+'drawable')=='@'+data[vector]['resource_id'][2:]
  child=list(t);assert len(child)==1 and child[0].tag=='target' and child[0].get(A+'name')==target and child[0].get(A+'animation')=='@'+data[anim]['resource_id'][2:]
 for name,dur,props in [(names[5],240,['trimPathEnd']),(names[6],250,['scaleX','scaleY'])]:
  t=trees[name];items=list(t.iter('objectAnimator'));assert [x.get(A+'propertyName') for x in items]==props
  for x in items:
   assert int(x.get(A+'duration'))==dur and A+'repeatCount' not in x.attrib and abs(number(x.get(A+'valueTo'))-(.82 if dur==240 else 1))<1e-5
  assert all(abs(number(x.get(A+'valueFrom'))-(.58 if dur==240 else .87))<1e-5 for x in items)
 print('OBHODUS115_ACTUAL_QS_3_STATES_2_ONE_SHOT_AVD_AND_MANIFEST_PASS',manifest_rid)
 return data
