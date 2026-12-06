#!/usr/bin/env python3
"""Home Flow: a neural-house monogram, native iconset plus portable fallback."""
import math, struct, sys, zlib
from pathlib import Path
def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
def seg(x,y,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(x-a[0]-dx*t,y-a[1]-dy*t)
def rgba(size):
    # Thick round house silhouette, with a branching neural junction and three nodes.
    roof=[(.255,.455),(.5,.244),(.745,.455)]
    walls=[(.30,.418),(.30,.704),(.70,.704),(.70,.418)]
    edges=list(zip(roof,roof[1:]))+list(zip(walls,walls[1:]))
    root=(.5,.585);nodes=[(.42,.467),(.58,.467),(.5,.625)]
    links=[(nodes[0],root),(nodes[1],root),(root,nodes[2])]
    out=bytearray()
    for y in range(size):
        for x in range(size):
            u,v=(x+.5)/size,(y+.5)/size
            qx,qy=max(abs(u-.5)-.29,0),max(abs(v-.5)-.29,0)
            alpha=round(255*min(1,max(0,.5-(math.hypot(qx,qy)-.15)*size)))
            r,g,b=255,86,63
            d=min(seg(u,v,a,b) for a,b in edges)-.027
            if size>=24:
                d=min(d,min(seg(u,v,a,b) for a,b in links)-.016,
                      min(math.hypot(u-cx,v-cy)-.033 for cx,cy in nodes))
            else:
                d=min(d,math.hypot(u-.5,v-.565)-.063)
            c=min(1,max(0,.5-d*size))
            out.extend((round(r+(255-r)*c),round(g+(255-g)*c),round(b+(255-b)*c),alpha))
    return bytes(out)
def png(size,raw):
    stride=4*size
    pixels=b''.join(b'\0'+raw[y*stride:(y+1)*stride] for y in range(size))
    return b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+png_chunk(b'IDAT',zlib.compress(pixels,9))+png_chunk(b'IEND',b'')
sizes={16,32,64,128,256,512,1024}
# Render 1024 from 512 by doubling for fast deterministic packaging; all sizes
# below 1024 are rendered independently for legibility.
images={}
for size in sorted(sizes):
    if size==1024:
        raw=images[512][0]; stride=512*4
        doubled=bytearray()
        for y in range(512):
            row=b''.join(raw[y*stride+x*4:y*stride+x*4+4]*2 for x in range(512))
            doubled.extend(row);doubled.extend(row)
        raw=bytes(doubled)
    else:
        raw=rgba(size)
    images[size]=(raw,png(size,raw))
if len(sys.argv)>2:
    dest=Path(sys.argv[2]);dest.mkdir(parents=True,exist_ok=True)
    for size in (16,32,128,256,512):
        (dest/f'icon_{size}x{size}.png').write_bytes(images[size][1])
        (dest/f'icon_{size}x{size}@2x.png').write_bytes(images[size*2][1])
def chunk(tag,data):
    return tag+struct.pack('>I',len(data)+8)+data
# Use legacy RGB + alpha mask for low resolutions, to avoid the small-icon
# decoder incompatibilities of some ICNS consumers. Native iconutil rebuilds
# the complete container during installation.
def rle(channel):
    out=bytearray()
    # Literal packets of at most 128 bytes are valid PackBits-style ICNS RLE.
    for i in range(0,len(channel),128):
        part=channel[i:i+128];out.append(len(part)-1);out.extend(part)
    return bytes(out)
parts=[]
for size,rgb,mask in ((16,b'is32',b's8mk'),(32,b'il32',b'l8mk')):
    raw=images[size][0]
    parts.extend((chunk(rgb,b''.join(rle(raw[c::4]) for c in range(3))),chunk(mask,raw[3::4])))
for tag,size in ((b'icp6',64),(b'ic07',128),(b'ic08',256),(b'ic09',512),(b'ic10',1024)):
    parts.append(chunk(tag,images[size][1]))
body=b''.join(parts)
Path(sys.argv[1]).write_bytes(b'icns'+struct.pack('>I',len(body)+8)+body)
