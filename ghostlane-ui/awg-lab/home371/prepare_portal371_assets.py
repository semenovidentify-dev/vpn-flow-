#!/usr/bin/env python3
"""Exact approved stills -> shared safe image window and small edge alpha.
Original full images remain private; the receipt records their hashes.
No synthesis/retouch or per-frame geometric changes."""
from pathlib import Path
from PIL import Image,ImageFilter
import hashlib,json,sys,statistics
src=Path(sys.argv[1]);dst=Path(__file__).parent
names=['00-Off.png','01-Connecting-25.png','02-Connecting-50.png','03-Connecting-75.png','04-On.png']
keys=['Off','First','Second','Hold','On']
expected={n:h for h,n in (line.split() for line in (src/'SHA256SUMS.txt').read_text().splitlines())}
window=(0,410,841,1685)
frames=[];pal=[]
for name,key in zip(names,keys):
    b=(src/name).read_bytes();assert hashlib.sha256(b).hexdigest()==expected[name]
    im=Image.open(src/name);assert im.size==(841,1870) and im.mode=='RGB'
    rgb=im.crop(window);w,h=rgb.size
    def colour(box):
        v=list(rgb.crop(box).getdata())
        return '0xFF'+''.join(f'{int(statistics.median(c)):02X}' for c in zip(*v))
    top=colour((0,0,w,25));bottom=colour((0,h-25,w,h))
    alpha=Image.new('L',(w,h))
    # Smooth alpha only in a narrow perimeter; ring sits within picture and
    # remains unobstructed. Uniform window and alpha on all frames.
    def smooth(k):
        k=max(0.,min(1.,k));return k*k*(3-2*k)
    alpha.putdata([round(255*smooth(min(x,w-1-x)/20)*smooth(min(y/55,(h-1-y)/55))) for y in range(h) for x in range(w)])
    rgba=rgb.convert('RGBA');rgba.putalpha(alpha)
    asset=f'obhodus_portal_{key.lower()}_371.webp'
    rgba.save(dst/asset,format="WEBP",quality=94,method=6,alpha_quality=100,exact=True)
    # Tiny local frost strip represents the actual 25dp overlap at the
    # bottom of the art (ground, not the ring or cat). Composite feathered
    # alpha against the same sampled ground, blur once at asset-prep time,
    # and keep the same horizontal registration on all five frames.
    ground=Image.new("RGB",(w,h),tuple(bytes.fromhex(bottom[4:])))
    ground.paste(rgba,(0,0),alpha)
    glass_window=(28,h-65,w-28,h)
    glass=ground.crop(glass_window).filter(ImageFilter.GaussianBlur(radius=11)).resize((360,36),Image.Resampling.LANCZOS)
    glass_asset=f'obhodus_glass_{key.lower()}_371.webp'
    glass.save(dst/glass_asset,format="WEBP",quality=90,method=6)
    pal.append(f'    PortalFrame371.{key}->Pair({top},{bottom})')
    frames.append({'frame':key,'approved_source':name,'approved_source_sha256':expected[name],'asset':asset,'sha256':hashlib.sha256((dst/asset).read_bytes()).hexdigest(),'size':list(rgba.size),'top':top,'bottom':bottom,'glass_asset':glass_asset,'glass_sha256':hashlib.sha256((dst/glass_asset).read_bytes()).hexdigest(),'glass_size':list(glass.size),'glass_window':list(glass_window)})
(dst/'portal371-receipt.json').write_text(json.dumps({'approved_size':[841,1870],'identical_safe_window':list(window),'alpha_feather_px':{'side':20,'top_bottom':55},'frames':frames},indent=2)+'\n')
(dst/'PortalPalette371.kt').write_text('package org.olcbox.app.ui.features.home\n\ninternal const val PortalArtworkHeightPerWidth371 = 1275f/841f\ninternal fun portalPalette371(frame:PortalFrame371):Pair<Long,Long> = when(frame){\n'+'\n'.join(pal)+'\n}\n')
