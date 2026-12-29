#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys,zipfile
r=json.loads((Path(__file__).parent/'asset-receipt.json').read_text())
with zipfile.ZipFile(sys.argv[1]) as z:
    for name,p in r['assets'].items():
        matches=[n for n in z.namelist() if n.endswith('/'+name)]
        assert len(matches)==1,(name,matches)
        assert hashlib.sha256(z.read(matches[0])).hexdigest()==p['sha256'],name
print('RC2_PACKAGED_FULL_PORTAL_ASSETS_PASS')
