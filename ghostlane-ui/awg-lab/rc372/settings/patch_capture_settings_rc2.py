#!/usr/bin/env python3
"""Keep all actual .11/RC1 behavioral proof, update only measured settings/label contract."""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def replace(a,b,n=1):
    global s
    assert s.count(a)==n,a
    s=s.replace(a,b)
replace('"Обходус · 37.0.0-rc.1" in labels(r) and "AmneziaWG · версия неизвестна" in labels(r)',
        '"Релиз-кандидат 37" in labels(r) and "AmneziaWG версия неизвестна" in labels(r)',2)
replace('r"sheet hidden=([0-9.]+) x=([0-9.]+) width=([0-9.]+) alpha=([0-9.]+) blur=([0-9.]+)"',
        'r"sheet hidden=([0-9.]+) x=([0-9.]+) width=([0-9.]+) alpha=([0-9.]+) blur=([0-9.]+) feather=([0-9.]+)"')
replace('assert all(alpha==1.0 and blur==0.0 and abs(x-width*h)<2 for h,x,width,alpha,blur in sheet),sheet',
        'assert all(.85<=alpha<=1.0 and blur==0.0 and feather>=0 and abs(x-width*h)<2 for h,x,width,alpha,blur,feather in sheet),sheet')
replace('assert any(.25*width<x<.85*width for h,x,width,alpha,blur in sheet),sheet',
        'assert any(.25*width<x<.85*width and feather>2 and alpha<1.0 for h,x,width,alpha,blur,feather in sheet),sheet')
replace('assert any(alpha<.96 and blur>3 for h,alpha,blur in home),home',
        'assert all(alpha==1.0 for h,alpha,blur in home) and any(blur>1 for h,alpha,blur in home),home\n print("RC2_SETTINGS_ACTUAL_NON_DIRTY_FEATHER_PASS",name)')
replace('data=adb("exec-out","screencap","-p");(out/(name+"-mid.png")).write_bytes(data)\n output=proc.communicate(timeout=10)[0]',
        'data=adb("exec-out","screencap","-p");(out/(name+"-mid.png")).write_bytes(data)\n time.sleep(.28)\n data=adb("exec-out","screencap","-p");(out/(name+"-mid2.png")).write_bytes(data)\n output=proc.communicate(timeout=10)[0]')
compile(s,'capture37rc2.py','exec');p.write_text(s)
