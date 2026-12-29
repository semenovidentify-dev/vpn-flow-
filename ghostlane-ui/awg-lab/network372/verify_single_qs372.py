#!/usr/bin/env python3
"""Read-only single QS tile gate for XML source or existing APK binary manifest; no icon edits/compile."""
from pathlib import Path
import sys,struct,zipfile,xml.etree.ElementTree as ET
ANDROID='{http://schemas.android.com/apk/res/android}'
COMPONENT='org.olcbox.app.vpn.service.engine.ObhodusLteTileLab'
LEGACY={'org.olcbox.app.vpn.service.engine.ObhodusWifiTileLab','.QuickSettingsTileService','org.olcbox.app.QuickSettingsTileService'}

def binary_manifest(raw):
 def u16(p):return struct.unpack_from('<H',raw,p)[0]
 def u32(p):return struct.unpack_from('<I',raw,p)[0]
 assert u16(0)==3 and u32(4)<=len(raw)
 strings=[];stack=[];root=None;pos=u16(2)
 while pos<len(raw):
  typ,hs,size=struct.unpack_from('<HHI',raw,pos);assert hs>=8 and size>=hs and pos+size<=len(raw)
  if typ==1:
   count,styles,flags,stringstart,_=struct.unpack_from('<IIIII',raw,pos+8);assert count<100000 and hs>=28
   def utf8_length(q):
    n=raw[q];return (((n&127)<<8|raw[q+1]),q+2) if n&128 else (n,q+1)
   def utf16_length(q):
    n=u16(q);return ((((n&0x7fff)<<16)|u16(q+2)),q+4) if n&0x8000 else (n,q+2)
   for idx in range(count):
    q=pos+stringstart+u32(pos+hs+idx*4)
    if flags&0x100:
     _,q=utf8_length(q);n,q=utf8_length(q);strings.append(raw[q:q+n].decode('utf-8'))
    else:
     n,q=utf16_length(q);strings.append(raw[q:q+n*2].decode('utf-16le'))
  elif typ==0x0102:
   def st(i):return None if i==0xffffffff else strings[i]
   ext=pos+16;ns,name,start,attrsize,count=struct.unpack_from('<IIHHH',raw,ext)
   assert attrsize>=20;attrs={}
   for idx in range(count):
    a=ext+start+idx*attrsize;ans,an,rv=struct.unpack_from('<III',raw,a);kind=raw[a+15];data=u32(a+16)
    k=('{'+st(ans)+'}' if st(ans) is not None else '')+st(an)
    v=st(rv) if rv!=0xffffffff else st(data) if kind==3 else ('true' if data else 'false') if kind==0x12 else f'@{data:08x}' if kind==1 else str(data)
    attrs[k]=v
   elem=ET.Element(st(name),attrs)
   if stack:stack[-1].append(elem)
   else:root=elem
   stack.append(elem)
  elif typ==0x0103:
   assert stack;stack.pop()
  pos+=size
 assert root is not None and not stack;return root

p=Path(sys.argv[1])
if p.suffix=='.apk':
 with zipfile.ZipFile(p) as z: manifest=binary_manifest(z.read('AndroidManifest.xml'))
else: manifest=ET.parse(p).getroot()
services=list(manifest.iter('service'))
qs=[e for e in services if e.get(ANDROID+'permission')=='android.permission.BIND_QUICK_SETTINGS_TILE']
assert len(qs)==1,[(e.get(ANDROID+'name'),e.get(ANDROID+'label')) for e in qs]
t=qs[0]
assert t.get(ANDROID+'name')==COMPONENT and t.get(ANDROID+'label')=='Обходус' and t.get(ANDROID+'exported')=='true'
assert t.get(ANDROID+'enabled','true')!='false'
assert all(e.get(ANDROID+'name') not in LEGACY for e in services)
assert [a.get(ANDROID+'name') for a in t.iter('action')]==['android.service.quicksettings.action.QS_TILE']
meta={x.get(ANDROID+'name'):x.get(ANDROID+'value') for x in t.iter('meta-data')}
assert meta.get('android.service.quicksettings.TOGGLEABLE_TILE')=='true'
assert 'android.service.quicksettings.ACTIVE_TILE' not in meta
print('SINGLE_ADAPTIVE_QS_TILE_372_PASS',p.name,'component='+COMPONENT,'label=Обходус','no_legacy=true','no_active_metadata=true')
