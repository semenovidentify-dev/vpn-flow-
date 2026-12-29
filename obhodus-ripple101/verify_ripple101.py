#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys,zipfile
meta=json.loads((Path(__file__).resolve().parent/'asset-receipt.json').read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(sys.argv[1]) as z:
 names=[n for n in z.namelist() if '/files/optical_ripple/' in n]
 assert len(names)==len(meta['assets'])
 for name,info in meta['assets'].items():
  matches=[n for n in names if n.endswith('/'+name)]
  assert len(matches)==1
  data=z.read(matches[0])
  assert len(data)==info['bytes'] and sha(data)==info['sha256']
 assert all(n.endswith('.webp') for n in names)
 assert all(not n.endswith(('.mp4','.mp3','.wav')) for n in names)
 print('OBHODUS101_EXACT_SIX_RIPPLE_WEBP_NO_VIDEO_PAYLOAD_PASS')
