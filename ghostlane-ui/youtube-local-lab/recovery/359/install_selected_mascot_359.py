#!/usr/bin/env python3
"""Convert the owner-selected repo-native SVG to bounded Android vector drawables."""
from pathlib import Path
import sys,re,xml.etree.ElementTree as ET
root=Path(sys.argv[1])/'sharedUI/src/commonMain/composeResources/drawable'
src=Path(sys.argv[2])
svg=ET.parse(src).getroot()
NS='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',NS)
def attr(n):return '{'+NS+'}'+n
def attrs(values):return {attr(k):str(v) for k,v in values.items()}
assert svg.tag.endswith('svg') and svg.get('viewBox')=='0 0 320 320'
def convert(node, dark=False):
    tag=node.tag.rsplit('}',1)[-1]
    if tag=='rect':
        assert node.get('width')=='320' and node.get('height')=='320' and node.get('rx')=='80'
        assert node.get('x','0')=='0' and node.get('y','0')=='0'
        return ET.Element('path',attrs({'fillColor':'#553437' if dark else node.get('fill'),
            'pathData':'M80 0H240Q320 0 320 80V240Q320 320 240 320H80Q0 320 0 240V80Q0 0 80 0Z'}))
    if tag=='path':
        a={'pathData':node.get('d'),'fillColor':node.get('fill','black')}
        a['fillColor']={'none':'#00000000','white':'#FFFFFF','black':'#000000'}.get(a['fillColor'],a['fillColor'])
        assert a['fillColor'].startswith('#') and a['pathData']
        if node.get('opacity'):a['fillAlpha']=node.get('opacity')
        if node.get('stroke'):
            a.update(strokeColor=node.get('stroke'),strokeWidth=node.get('stroke-width','1'),
                strokeLineCap=node.get('stroke-linecap','butt'),strokeLineJoin=node.get('stroke-linejoin','miter'))
            if node.get('opacity'):a['strokeAlpha']=node.get('opacity')
        return ET.Element('path',attrs(a))
    if tag=='g':
        t=node.get('transform','')
        r=re.fullmatch(r'rotate\(([-.0-9]+),([-.0-9]+),([-.0-9]+)\)',t)
        m=re.fullmatch(r'translate\(([-.0-9]+),([-.0-9]+)\) scale\(([-.0-9]+)\)',t)
        if r:
            a=dict(zip(('rotation','pivotX','pivotY'),r.groups()))
        elif m:
            x,y,scale=m.groups();a={'translateX':x,'translateY':y,'scaleX':scale,'scaleY':scale}
        elif t=='':
            a={}
        else: raise RuntimeError(f'unexpected transform {t}')
        g=ET.Element('group',attrs(a))
        for child in node:g.append(convert(child,dark))
        return g
    raise RuntimeError(f'unexpected SVG tag: {tag}')
for filename,dark in [('obhodus_menu_youtube.xml',False),('obhodus_menu_youtube_dark.xml',True)]:
    result=ET.Element('vector',attrs({'width':'32dp','height':'32dp','viewportWidth':'320','viewportHeight':'320'}))
    for node in svg:result.append(convert(node,dark))
    assert len(list(result.iter('path'))) in range(7,20)
    ET.indent(result,space='    ')
    path=root/filename
    assert path.is_file()
    path.write_text('<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(result,encoding='unicode')+'\n')
    ET.parse(path)
print('OBHODUS_359_SELECTED_VECTOR_SOURCE_PASS')
