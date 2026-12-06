#!/usr/bin/env python3
"""Generate the bundled macOS icon without third-party dependencies."""
import math, struct, sys, zlib
def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
def icon(size):
    pixels = bytearray()
    for y in range(size):
        pixels.append(0)
        for x in range(size):
            u,v=(x+.5)/size,(y+.5)/size
            qx,qy=max(abs(u-.5)-.28,0),max(abs(v-.5)-.28,0)
            d=math.hypot(qx,qy)-.15
            alpha=round(255*min(1,max(0,.5-d*size)))
            r,g,b=255,round(90-15*v),round(66-6*v)
            # A simple white voice-wave mark; five rounded vertical strokes.
            for j,half in enumerate((.072,.135,.205,.135,.072)):
                cx=.5+(j-2)*.10
                dist=math.hypot(u-cx,max(abs(v-.5)-half,0))-.029
                coverage=min(1,max(0,.5-dist*size))
                r=round(r+(255-r)*coverage);g=round(g+(255-g)*coverage);b=round(b+(255-b)*coverage)
            pixels.extend((r,g,b,alpha))
    return b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+png_chunk(b'IDAT',zlib.compress(pixels,9))+png_chunk(b'IEND',b'')
entries=[]
for tag,size in ((b'icp4',16),(b'icp5',32),(b'icp6',64),(b'ic07',128),(b'ic08',256),(b'ic09',512)):
    data=icon(size);entries.append(tag+struct.pack('>I',len(data)+8)+data)
body=b''.join(entries)
with open(sys.argv[1],'wb') as f:f.write(b'icns'+struct.pack('>I',len(body)+8)+body)
