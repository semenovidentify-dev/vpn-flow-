#!/usr/bin/env python3
"""Check real emulator captures against full-bleed registered source. Pillow only.
This gate ignores system chrome and the action card. It fits only plausible root
insets; there is no independent x-scale or crop per area/edge."""
from pathlib import Path
from PIL import Image,ImageOps
import sys,statistics
D=Path(__file__).resolve().parent

def prove(p,mode):
 actual=Image.open(p).convert('RGB');w,h=actual.size; aw=180;ah=round(h*aw/w)
 im=actual.resize((aw,ah),Image.Resampling.BILINEAR)
 source=Image.open(D/'assets'/f'portal37_full_{mode}.webp').convert('RGB')
 xs=[2,5,12,25,48,70,90,110,132,155,168,175,177];ys=[round(ah*y) for y in (.16,.20,.25,.30,.35,.40,.45,.50,.55,.60,.65,.69)]
 roots=[]
 for t in range(0,round(ah*.07)+1,3):
  for b in range(0,round(ah*.05)+1,3):
   rh=ah-t-b
   rendered=ImageOps.fit(source,(aw,rh),Image.Resampling.BILINEAR)
   points=[(x,y,sum(abs(a-b) for a,b in zip(im.getpixel((x,y)),rendered.getpixel((x,y-t))))/3) for y in ys for x in xs if t<=y<ah-b]
   mean=statistics.mean(v for _,_,v in points);edge=statistics.mean(v for x,_,v in points if x<12 or x>168)
   roots.append((mean,edge,t,b))
 best=min(roots,key=lambda a:a[0]+a[1]);print(p.name,mode,'full-frame mean / edge RGB delta / root insets=',best)
 # Both central and outer columns must match the SAME full art projection.
 assert best[0]<23 and best[1]<25,(p,best)
 return best
if __name__=='__main__':
 folder=Path(sys.argv[1]);prove(folder/'portal-cancel-off.png','off');prove(folder/'portal-global-on.png','on')
 print('RC2_ACTUAL_FULL_BLEED_FRAME_AND_EDGE_REGISTRATION_PASS')
