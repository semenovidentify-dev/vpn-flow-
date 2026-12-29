#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys,tarfile,shutil,re
ROOT=Path(__file__).parent
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
A=Path('sharedUI/src/commonMain/composeResources/files')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 t=Path(sys.argv[1]);archive=Path(sys.argv[2]);out=Path(sys.argv[3])
 receipt=json.loads((ROOT/'receipt.json').read_text())
 assert receipt['samples']==984 and receipt['pages']==260 and receipt['bytes']==22221387 and len(receipt['sha256'])==265
 p=t/C/'FullPortal37.kt'
 assert sha(p)=='8d3e410f9c52b82fe36cf0cd0a905445f2bc7b0c991ef4881ef5699fe4e5ce82'
 s=p.read_text()
 anchor='internal data class RipplePose102'
 assert s.count(anchor)==1 and s.count('import kotlinx.coroutines.flow.first\n')==1
 head=s[:s.index(anchor)].replace('import kotlinx.coroutines.flow.first\n','import kotlinx.coroutines.flow.collectLatest\n')
 p.write_text(head+(ROOT/'tail.kt').read_text())
 index=t/C/'RippleIndex111.kt';assert not index.exists();shutil.copyfile(ROOT/index.name,index)
 # Restore verified archive without traversal, symlinks, extras or unexpected names.
 target=t/A/'optical_ripple111';assert not target.exists();target.mkdir(parents=True)
 with tarfile.open(archive,'r:*') as z:
  members=z.getmembers()
  assert len(members)==len(receipt['sha256']) and set(x.name for x in members)==set(receipt['sha256'])
  total=0
  for x in members:
   assert x.isfile() and re.fullmatch(r'(?:pages/[a-z0-9-]+\.webp|static/(?:off|on)(?:-frost)?\.webp|timeline\.json)',x.name),x.name
   b=z.extractfile(x).read();assert hashlib.sha256(b).hexdigest()==receipt['sha256'][x.name]
   dest=target/x.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b);total+=len(b)
 assert total==receipt['bytes']
 # Retain exact old source/receipts for lineage tests, remove only superseded
 # six optical bitmaps in the experimental package; independent sphere is added next.
 old=t/A/'optical_ripple'
 names={'on-strip.webp','on-frost.webp','pending-atlas.webp','off-strip.webp','off-frost.webp','finish-atlas.webp'}
 assert {x.name for x in old.iterdir()}==names
 removed={x:sha(old/x) for x in names}
 for x in names:(old/x).unlink()
 out.write_text(json.dumps({'schema':1,'version':'1.1.1','source_before':'8d3e410f9c52b82fe36cf0cd0a905445f2bc7b0c991ef4881ef5699fe4e5ce82','renderer_after':sha(p),'index_sha256':sha(index),'pack_archive_sha256':sha(archive),'receipt_sha256':sha(ROOT/'receipt.json'),'samples':984,'pages':260,'files':265,'bytes':total,'removed_legacy_assets':removed,'all_pack_source_hashes_verified':True},sort_keys=True,indent=2)+'\n')
 print('OBHODUS111_EXACT_WATER_SOURCE_AND_265_ASSETS_PASS')
if __name__=='__main__':main()
