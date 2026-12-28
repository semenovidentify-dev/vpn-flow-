#!/usr/bin/env python3
"""Derive static packaged photo/frost/theme data from one owner-approved artwork.
No on-device blur, no baked native UI, no raw reference board in APK.
"""
from pathlib import Path
from PIL import Image,ImageFilter,ImageStat,ImageOps,ImageChops
import hashlib,json,sys
source=Path(sys.argv[1]);out=Path(__file__).parent
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
raw=ImageOps.exif_transpose(Image.open(source)).convert('RGB')
original=raw.size
# Preserve composition/aspect and enough width for Pixel; avoid unbounded decoded bitmaps.
raw.thumbnail((1080,1800),Image.Resampling.LANCZOS)
w,h=raw.size
if w<300 or h<400 or h<=w:raise ValueError('Expected approved portrait artwork only')
photo=raw.convert('RGBA');alpha=Image.new('L',(w,h))
fade_top=max(12,round(h*30/643));fade_bottom=max(12,round(h*24/643));fade_side=max(8,round(w*.027))
for y in range(h):
 t=min(1.,y/fade_top,(h-1-y)/fade_bottom);alpha.paste(int(255*t*t*(3-2*t)),(0,y,w,y+1))
# Fit on short screens leaves a few pixels of side extension; feather them
# against the matching sky, rather than a hard vertical photo boundary.
side=Image.new('L',(w,h))
for x in range(w):
 t=min(1.,x/fade_side,(w-1-x)/fade_side);side.paste(int(255*t*t*(3-2*t)),(x,0,x+1,h))
alpha=ImageChops.multiply(alpha,side)
photo.putalpha(alpha)
photo_path=out/'obhodus_photo_home_369.png';photo.save(photo_path,optimize=True)
frost=raw.copy();frost.thumbnail((488,800),Image.Resampling.LANCZOS);frost=frost.filter(ImageFilter.GaussianBlur(radius=26))
frost_path=out/'obhodus_settings_frost_369.jpg';frost.save(frost_path,quality=84,optimize=True)
# Sample the feathered image boundaries so static sky continuation meets the
# photograph without an arbitrary blue horizontal strip.
def sample(box): return tuple(round(x) for x in ImageStat.Stat(raw.crop(box)).median)
def muted(rgb):
 luminance=.213*rgb[0]+.715*rgb[1]+.072*rgb[2]
 return tuple(round(luminance+.13*(x-luminance)) for x in rgb)
def argb(rgb):return '0xFF'+''.join(f'{x:02X}' for x in rgb)
top=sample((0,0,w,min(h,fade_top)));bottom=sample((0,h-fade_bottom,w,h))
constants=out/'PhotoPalette369.kt';constants.write_text('package org.olcbox.app.ui.features.home\n\n'+
 f'internal const val PhotoHeightPerWidth369:Float = {h/w:.8f}f\n'+
 f'internal const val PhotoSkyTop369:Long = {argb(top)}\n'+f'internal const val PhotoSkyBottom369:Long = {argb(bottom)}\n'+
 f'internal const val PhotoSkyTopMuted369:Long = {argb(muted(top))}\n'+f'internal const val PhotoSkyBottomMuted369:Long = {argb(muted(bottom))}\n')
receipt={'source_sha256':sha(source),'source_dimensions':list(original),'packaged_dimensions':[w,h],'photo_sha256':sha(photo_path),'frost_sha256':sha(frost_path),'palette_sha256':sha(constants),'feather_top':fade_top,'feather_bottom':fade_bottom,'feather_side':fade_side,'blur_radius_px_scaled':26}
(out/'artwork369-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,sort_keys=True))
