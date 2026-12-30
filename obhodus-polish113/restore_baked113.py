from pathlib import Path
import hashlib,json,sys,tarfile,io,re
R=Path(__file__).parent;root=Path(sys.argv[1]);out=Path(sys.argv[2])
def sha(b):return hashlib.sha256(b).hexdigest()
m=json.loads((R/'parts/manifest.json').read_text()); assert m['archive_sha256']=='cd6582724a99191aa21b2ab63b2d1d1c7809ab05708972f948b9ad6e7ae15f3a' and len(m['sha256'])==265 and len(m['parts'])==39
b=bytearray()
for n,o in m['parts'].items():
 p=(R/'parts'/n).read_bytes();assert len(p)==o['bytes'] and sha(p)==o['sha256'];b.extend(p)
assert len(b)==m['archive_bytes'] and sha(b)==m['archive_sha256']
assets=root/'sharedUI/src/commonMain/composeResources/files/optical_ripple111'
dest=assets/'original';assert not dest.exists();dest.mkdir()
with tarfile.open(fileobj=io.BytesIO(b)) as z:
 members=z.getmembers();assert set(x.name for x in members)==set(m['sha256'])-set(m['shared_exact']) and len(members)==263
 for x in members:
  assert x.isfile() and re.fullmatch(r'(?:pages/[a-z0-9-]+\.webp|static/(?:off|on)(?:-frost)?\.webp|timeline\.json)',x.name),x.name
  d=z.extractfile(x).read();assert sha(d)==m['sha256'][x.name]
  t=dest/x.name;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(d)
for n in m['shared_exact']:
 assert sha((assets/n).read_bytes())==m['sha256'][n]
out.write_text(json.dumps({'archive_sha256':m['archive_sha256'],'original_assets':m['sha256'],'shared_exact':m['shared_exact'],'installed_assets':263,'samples':984,'pages':260},sort_keys=True,indent=2)+'\n')
print('OBHODUS113_ORIGINAL_OPTICAL_265_ASSETS_PASS')
