#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).parent.parent
parts=ROOT/'parts';m=json.loads((parts/'manifest.json').read_text())
assert m['schema']==1 and m['archive_sha256']=='f518b4b489c0ce8cf6aef9bcfc3c5d91b65b2eb1ef01507105804c0cc8c4beae' and m['archive_bytes']==22425600
assert list(m['parts'])==[f'pack-{i:03d}' for i in range(33)]
assert set(p.name for p in parts.iterdir())==set(m['parts'])|{'manifest.json'}
out=Path(sys.argv[1]);assert not out.exists()
h=hashlib.sha256();total=0
with out.open('wb') as f:
 for name,info in m['parts'].items():
  b=(parts/name).read_bytes();assert len(b)==info['bytes'] and hashlib.sha256(b).hexdigest()==info['sha256']
  f.write(b);h.update(b);total+=len(b)
assert h.hexdigest()==m['archive_sha256'] and total==m['archive_bytes']
print('OBHODUS111_PINNED_PACK_33_PARTS_ARCHIVE_PASS')
