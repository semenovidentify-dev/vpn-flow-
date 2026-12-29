#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def replace(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a))
    s=s.replace(a,b)
replace('Релиз-кандидат 37','37 RC',2)
replace('assert all(.85<=alpha<=1.0 and blur==0.0 and feather>=0 and abs(x-width*h)<2 for h,x,width,alpha,blur,feather in sheet),sheet',
'''assert all(0<alpha<1.0 and blur>0 and feather>=0 and abs(x-width*h)<2 and abs(alpha-(1-h)*(.65+.35*(1-h)))<.003 and abs(blur-18*2.625*h)<.1 for h,x,width,alpha,blur,feather in sheet),sheet
 # At least three actual frame bands and meaningful opacity/blur evolution.
 bands={int(h*5) for h,x,width,alpha,blur,feather in sheet}
 assert len(bands)>=3 and max(v[3] for v in sheet)-min(v[3] for v in sheet)>.20 and max(v[4] for v in sheet)-min(v[4] for v in sheet)>5,(bands,sheet)
 if opening:
  assert re.search(r"sheet-rest hidden=0.0 alpha=1.0 blur=0.0 feather=0.0",log),log''')
replace('assert any(.25*width<x<.85*width and feather>2 and alpha<1.0 for h,x,width,alpha,blur,feather in sheet),sheet',
        'assert any(.25*width<x<.85*width and feather>2 and alpha<.85 and blur>5 for h,x,width,alpha,blur,feather in sheet),sheet')
replace('RC2_SETTINGS_ACTUAL_NON_DIRTY_FEATHER_PASS','RC3_ACTUAL_FULL_SETTINGS_CONTENT_BLUR_ALPHA_PASS')
replace('AWG371_ACTUAL_RIGHT_SLIDE_BOTH_DIRECTIONS_HOME_ONLY_BLUR_OPAQUE_SHEET_PASS','RC3_ACTUAL_RIGHT_SLIDE_BOTH_DIRECTIONS_CONTENT_ALPHA_BLUR_PASS')
replace('str(x2),"1000","1600"','str(x2),"1000","2400"')
replace('time.sleep(.42)','time.sleep(.40)')
replace('time.sleep(.28)\n data=adb("exec-out","screencap","-p");(out/(name+"-mid2.png")).write_bytes(data)',
'''time.sleep(.43)
 data=adb("exec-out","screencap","-p");(out/(name+"-mid2.png")).write_bytes(data)
 time.sleep(.43)
 data=adb("exec-out","screencap","-p");(out/(name+"-mid3.png")).write_bytes(data)''')
replace('print("AWG371_ACTUAL_REDUCED_MOTION_HOLD_WITHOUT_ON_PASS")',
'''print("AWG371_ACTUAL_REDUCED_MOTION_HOLD_WITHOUT_ON_PASS")
# This actual slow interior gesture runs with Android animator scale zero.
adb("logcat","-c",check=False)
shell("input","swipe","850","1000","280","1000","1200")
r=scan("settings-reduced-motion-open")
assert "Подключения" in labels(r), labels(r)
log=adb("logcat","-d","-s","UIProof371Motion",check=False).decode(errors="replace")
(out/"settings-reduced-motion-logcat.txt").write_text(log)
rows=[tuple(map(float,x)) for x in re.findall(r"sheet hidden=([0-9.]+) x=([0-9.]+) width=([0-9.]+) alpha=([0-9.]+) blur=([0-9.]+) feather=([0-9.]+)",log)]
assert len(rows)>=2 and all(alpha==1 and blur==0 and feather==0 for h,x,width,alpha,blur,feather in rows),rows
shell("input","keyevent","4")
r=scan("settings-reduced-motion-close")
check_primary(r,"Разблокировать")
print("RC3_ACTUAL_REDUCED_MOTION_SETTINGS_NO_FILTER_PASS")''')
compile(s,'capture37rc3.py','exec')
p.write_text(s)
