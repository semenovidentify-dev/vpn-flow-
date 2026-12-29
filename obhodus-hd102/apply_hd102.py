#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,sys
ROOT=Path(__file__).resolve().parent
BASE='5608a155f4d64f5f635326de3e94fe8c95d024e3'
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
R=Path('sharedUI/src/commonMain/composeResources/files/optical_ripple')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 target=Path(sys.argv[1]);out=Path(sys.argv[2])
 meta=json.loads((ROOT/'asset-receipt.json').read_text())
 old=json.loads((ROOT.parent/'obhodus-ripple101/asset-receipt.json').read_text())
 assert meta['source_sha256']==old['work_reference_sha256']=='273cbff96b976a88db789e9abffe1eee4c482709e27ee951de3730b87bc66b1d'
 current=target/C/'FullPortal37.kt'
 assert sha(current)==meta['renderer_base_sha256']=='127ef4c5932fdc31f749d61c23450f01d7ac782ce49a9cc75bcaa9144ad86f70'
 hd=ROOT/'FullPortal37.kt';assert sha(hd)==meta['renderer_hd_sha256']=='662da91d087ef1377f89b4921618d4d312a644787caac27e5a4f789a6ce02b4c'
 # The user-approved HD renderer changes only bitmap dimensions and atlas
 # indexing. All stop/cancel/return/gesture/status logic is literally retained.
 prior=current.read_text();expect=prior
 for a,b in [('loadRipple101("off-strip",432,647)','loadRipple101("off-strip",720,1078)'),
             ('loadRipple101("on-strip",432,647)','loadRipple101("on-strip",720,1078)'),
             ('loadRipple101("pending-atlas",1536,2875)','loadRipple101("pending-atlas",3840,2874)'),
             ('loadRipple101("finish-atlas",1536,1725)','loadRipple101("finish-atlas",3840,1916)'),
             ('IntOffset((index%4)*384,(index/4)*575),srcSize=IntSize(384,575)',
              'IntOffset((index%6)*640,(index/6)*958),srcSize=IntSize(640,958)')]:
  assert expect.count(a)==1;expect=expect.replace(a,b)
 assert expect==hd.read_text()
 assert meta['normalized_frame']==[720,1616] and meta['tile_size']==[640,958] and meta['atlas_columns']==6
 assert meta['pending_frames']==17 and meta['finish_frames']==12 and meta['sample_hz']==12
 assert meta['old_logical_canvas']==[432,970] and meta['old_logical_strip']==[0,116,432,647]
 assert set(meta['assets'])==set(old['assets'])
 assets=target/R
 assert set(x.name for x in assets.iterdir())==set(old['assets'])
 for name,info in old['assets'].items():assert sha(assets/name)==info['sha256']
 for name,info in meta['assets'].items():
  assert max(info['size'])<=4096 and info['rgba_bytes']==info['size'][0]*info['size'][1]*4
  if name.endswith('-frost.webp'):
   assert info['sha256']==old['assets'][name]['sha256']
  else:
   p=ROOT/'assets'/name
   assert sha(p)==info['sha256'] and p.stat().st_size==info['bytes']
   shutil.copyfile(p,assets/name)
 for name,info in meta['assets'].items():assert sha(assets/name)==info['sha256']
 shutil.copyfile(hd,current)
 qs=ROOT.parent/'obhodus-qs102/obhodus_qs_lte_lab.xml'
 assert sha(qs)=='272d076b0df458b42a832f695a49e864857043e8fc9a1ce9f79b86196d330d6d'
 meta.update(schema=1,base=BASE,version='1.0.2',version_code=101011,qs_source_sha256=sha(qs),
     only_renderer_dimensions_changed=True,original_preview_receipt_retained=True,
     actual_pixel_perf_measured=False)
 out.write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
 print('HD102_EXACT_UI_STOP_RENDERER_DIMENSIONS_6_ASSETPROOF_PASS')
if __name__=='__main__':main()
