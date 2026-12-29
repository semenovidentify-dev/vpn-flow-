#!/usr/bin/env python3
"""Future normal Gradle reconstruction: replace the established tile resource
without changing component/label/logic or the drawable's resource name."""
from pathlib import Path
import hashlib,sys,xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
A='{http://schemas.android.com/apk/res/android}'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def validate(p):
 root=ET.parse(p).getroot()
 assert root.tag=='vector'
 assert root.get(A+'width')==root.get(A+'height')=='24dp'
 assert root.get(A+'viewportWidth')==root.get(A+'viewportHeight')=='24'
 paths=list(root);assert len(paths)==3 and all(x.tag=='path' for x in paths)
 assert [x.get(A+'strokeWidth') for x in paths[:2]]==['1.65','1.75']
 assert [x.get(A+'strokeAlpha') for x in paths[:2]]==['0.5','0.85']
 assert all(x.get(A+'strokeColor')=='#FFFFFFFF' and x.get(A+'fillColor')=='#00000000' for x in paths[:2])
 assert paths[2].get(A+'fillColor')=='#FFFFFFFF' and paths[2].get(A+'fillAlpha')=='1'
 assert all(not v.startswith('@') for x in root.iter() for v in x.attrib.values())
 return root
if __name__=='__main__':
 p=HERE/'obhodus_qs_lte_lab.xml';validate(p)
 if len(sys.argv)>1:
  target=Path(sys.argv[1])/'androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'
  original=HERE.parent/'ghostlane-ui/awg-lab/home369/ic_tile_obhodus_adaptive_369.xml'
  assert target.read_bytes()==original.read_bytes()
  target.write_bytes(p.read_bytes())
 print('QS102_APPROVED_STATIC_VECTOR_SOURCE_PASS')
