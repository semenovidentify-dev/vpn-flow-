#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r={'base':'d85a781852434e21035fc10870b1f20cfd03c214','version':'37.0.0-rc.2','version_code':101002,'home_assets':json.loads((D/'home/asset-receipt.json').read_text()),'home_sources':json.loads((D/'home/source-receipt.json').read_text()),'overlay_sha256':{str(p.relative_to(D)):sha(p) for p in sorted(D.rglob('*')) if p.is_file()}}
Path(sys.argv[1]).write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
