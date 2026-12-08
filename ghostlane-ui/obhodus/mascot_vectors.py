"""Shared vector geometry for the approved portal cat, in a 320-unit viewport.

Cubic curves replace the old traced polygons. The face, opening and outer
silhouette are identical in the colored, themed and quick settings variants.
No raster assets, runtime drawing work or changes to connection state.
"""
import re
import xml.etree.ElementTree as ET

INK="#111318"
WHITE="#FFFFFF"
LIME="#C6FF4D"
LAVENDER="#E8E6FF"
ROUND="M76 8 H244 A68 68 0 0 1 312 76 V244 A68 68 0 0 1 244 312 H76 A68 68 0 0 1 8 244 V76 A68 68 0 0 1 76 8 Z"
# The previous portal bounds and face proportions are retained. The head and
# opening are joined into a single silhouette rather than overlapping strokes.
OUTER="M37 209 C37 198 55 188 85 181 C93 164 96 151 100 135 C104 119 110 114 118 119 C125 123 135 132 144 140 Q160 139 176 140 C185 132 195 123 202 119 C210 114 216 119 220 135 C224 151 227 164 235 181 C265 188 283 198 283 209 C283 228 228 242 160 242 C92 242 37 228 37 209 Z"
INNER="M85 219 C86 198 94 185 102 166 C108 149 107 130 114 128 C120 127 136 145 141 148 Q143 150 146 150 H174 Q177 150 179 148 C184 145 200 127 206 128 C213 130 212 149 218 166 C226 185 234 198 235 219 C214 225 187 228 160 228 C133 228 106 225 85 219 Z"
EYES="M128.5 184 A6.5 6.5 0 1 1 141.5 184 A6.5 6.5 0 1 1 128.5 184 Z M178.5 184 A6.5 6.5 0 1 1 191.5 184 A6.5 6.5 0 1 1 178.5 184 Z"
MOUTH="M153 196 H167"
RAYS="M205 94 L216 67 M229 111 L249 90 M246 136 L272 123"

def fill(color,d):
    return f'    <path android:fillColor="{color}" android:fillType="evenOdd" android:pathData="{d}"/>\n'

def stroke(d,color,width):
    return f'    <path android:pathData="{d}" android:fillColor="#00000000" android:strokeColor="{color}" android:strokeWidth="{width}" android:strokeLineCap="round" android:strokeLineJoin="round"/>\n'

def vector(body,viewport=320,dp=160):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="{dp}dp" android:height="{dp}dp" android:viewportWidth="{viewport}" android:viewportHeight="{viewport}">
{body}</vector>
'''

def group(body,attrs=""):
    return f'    <group{(" "+attrs) if attrs else ""}>\n'+body+'    </group>\n'

def clipped(body,d):
    return group(f'    <clip-path android:pathData="{d}"/>\n'+body)

def portal(monochrome=False):
    ink="#FFFFFFFF" if monochrome else INK
    body=fill(ink,OUTER+" "+INNER) if monochrome else fill(ink,OUTER)+fill(WHITE,INNER)
    return body+fill(ink,EYES)+stroke(MOUTH,ink,6.5)+stroke(RAYS,ink,11)

def safe(body):
    # Centered 76.8-unit art viewport; actual painted bounds fit inside the
    # adaptive icon's central 66dp circle, including the round ray ends.
    return group(body,'android:scaleX="0.24" android:scaleY="0.24" android:translateX="15.6" android:translateY="15.6"')

def launcher(background=LIME,dp=108):
    return vector(fill(background,ROUND)+portal(),320,dp)

def launcher_foreground():
    return vector(safe(portal()),108,108)

def monochrome():
    return vector(safe(portal(True)),108,108)

def tile():
    # Keep a generous 24dp viewBox with optically centered ink, no clipping.
    return vector(group(portal(True),'android:scaleX="1.15" android:scaleY="1.15" android:translateX="-24" android:translateY="-14"'),320,24)

def circle(x,y,r):
    return f"M{x-r} {y} A{r} {r} 0 1 1 {x+r} {y} A{r} {r} 0 1 1 {x-r} {y} Z"

def roundrect(x,y,w,h,r):
    return f"M{x+r} {y} H{x+w-r} A{r} {r} 0 0 1 {x+w} {y+r} V{y+h-r} A{r} {r} 0 0 1 {x+w-r} {y+h} H{x+r} A{r} {r} 0 0 1 {x} {y+h-r} V{y+r} A{r} {r} 0 0 1 {x+r} {y} Z"

def static_scene(source,connected):
    # Reuse the exact current Canvas paths, not a second traced mascot.
    def take(name):
        m=re.search(r'private val '+name+r' = path\("([^"]+)"\)',source)
        assert m,name
        return m.group(1)
    head=fill(WHITE,take("head"))+stroke(take("head"),INK,10)
    if connected:
        head+=fill(INK,take("glasses"))
        art=clipped(clipped(head,take("roundedBodyCut")),"M0 0 H320 V277 H0 Z")
        art+=fill(WHITE,take("star"))+stroke(take("star"),INK,9)
    else:
        head+=fill(INK,circle(117,184,7.5)+" "+circle(174,184,7.5))+fill(INK,roundrect(135,194,20,7,3.5))
        art=clipped(group(head,'android:pivotX="143" android:pivotY="110" android:scaleX="0.9" android:scaleY="0.9" android:translateX="16" android:translateY="-16"'),"M0 0 H320 V241 H0 Z")
        art+=stroke("M214 58 L220 35 M237 70 L253 51 M251 90 L272 83",INK,11)
        art+=fill(INK,roundrect(68,225,23,51,9))+fill(INK,roundrect(229,225,23,51,9))
        beam=roundrect(48,185,224,56,11)
        art+=fill(LAVENDER,beam)+clipped(fill(INK,take("stripes")),beam)+stroke(beam,INK,7)
        for x in (62,213):
            art+=group(fill(WHITE,take("paw"))+stroke(take("paw"),INK,7),f'android:translateX="{x}" android:translateY="176"')
    return vector(fill(LIME if connected else LAVENDER,ROUND)+clipped(art,ROUND))

def validate():
    ns="{http://schemas.android.com/apk/res/android}"
    for xml in (launcher(),launcher("#E4E2FA",40),launcher_foreground(),monochrome(),tile()):
        v=ET.fromstring(xml)
        paths=[x.get(ns+"pathData") for x in v.iter("path")]
        assert (OUTER in paths and INNER in paths) or OUTER+" "+INNER in paths
        assert EYES in paths and MOUTH in paths and RAYS in paths
        assert all(x.get(ns+"strokeLineCap")=="round" and x.get(ns+"strokeLineJoin")=="round" for x in v.iter("path") if x.get(ns+"strokeWidth"))
    # Conservative bounds of visible geometry (curve control points may lie
    # outside the exact contour). Check all bounds in the circular safe zone.
    # Portal ellipse and upper ray fan are tested independently.
    # The outer cubic control points provide conservative bounds. Subdivide
    # each segment once: its two convex hulls bound the true curve more
    # tightly than the rectangular bounds of the whole portal.
    def midpoint(a,b):
        return ((a[0]+b[0])/2,(a[1]+b[1])/2)
    def inside(p):
        return ((p[0]-160)**2+(p[1]-160)**2)**.5*.24 <= 33
    start=(37.0,209.0)
    tokens=re.findall(r"[A-Za-z]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)",OUTER)
    assert tokens[0]=="M" and tokens[-1]=="Z"
    i=3
    while i<len(tokens)-1:
        command=tokens[i]; i+=1
        n=3 if command=="C" else 2
        assert command in ("C","Q")
        points=[start]+[(float(tokens[i+2*j]),float(tokens[i+2*j+1])) for j in range(n)]
        i+=2*n
        start=points[-1]
        left=[points[0]]; right=[points[-1]]
        while len(points)>1:
            points=[midpoint(a,b) for a,b in zip(points,points[1:])]
            left.append(points[0]); right.append(points[-1])
        assert all(inside(p) for p in left+right)
    for x,y in ((205,94),(216,67),(229,111),(249,90),(246,136),(272,123)):
        assert ((x*.24+15.6-54)**2+(y*.24+15.6-54)**2)**.5 + 5.5*.24 <= 33
    assert 37*1.15-24>0 and 283*1.15-24<320
    assert 61.5*1.15-14>0 and 242*1.15-14<320
