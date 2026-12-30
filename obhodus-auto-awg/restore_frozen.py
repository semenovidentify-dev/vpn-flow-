from pathlib import Path
import hashlib,json,tarfile,io,sys
R=Path(__file__).parent;root=Path(sys.argv[1]);m=json.loads((R/'freeze/manifest.json').read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
assert m['archive_sha256']=='a86fc4130b4cbbbf32af160f0c9396281b91aaef858f3ba0e582f47b3aa27c92' and len(m['parts'])==22 and len(m['files'])==17
out=bytearray()
for n,o in m['parts'].items():
 b=(R/'freeze/parts'/n).read_bytes();assert len(b)==o['size'] and sha(b)==o['sha256'];out.extend(b)
assert len(out)==m['archive_size'] and sha(out)==m['archive_sha256']
assert not root.exists();root.mkdir()
with tarfile.open(fileobj=io.BytesIO(out),mode='r:gz') as t:
 members=t.getmembers();assert set(x.name for x in members)==set(m['files']) and len(members)==len(m['files'])
 for x in members:
  assert x.isfile() and '..' not in Path(x.name).parts and not Path(x.name).is_absolute()
  b=t.extractfile(x).read();e=m['files'][x.name];assert len(b)==e['size'] and sha(b)==e['sha256']
  dest=root/x.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
assert not list(root.rglob('*.apk'))
print('AUTO114_PUBLIC_FROZEN_NATIVE_AND_RECEIPTS_EXACT_NO_APK')
