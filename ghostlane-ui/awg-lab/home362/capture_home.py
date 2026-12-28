#!/usr/bin/env python3
"""Actual emulator home: verify both route buttons; no VPN route/key."""
import subprocess,time,pathlib,sys,xml.etree.ElementTree as ET
out=pathlib.Path(sys.argv[1]);pkg,launch=sys.argv[2:]
def adb(*args):return subprocess.check_output(["adb",*args])
def capture(name):
    time.sleep(2)
    try:adb("shell","uiautomator","dump","/sdcard/home362.xml")
    except subprocess.CalledProcessError:
        time.sleep(2);adb("shell","uiautomator","dump","/sdcard/home362.xml")
    xml=adb("exec-out","cat","/sdcard/home362.xml")
    (out/(name+".xml")).write_bytes(xml)
    (out/(name+".png")).write_bytes(adb("exec-out","screencap","-p"))
    return ET.fromstring(xml)
def confirm(root):
    visible=[n for n in root.iter("node") if n.get("visible-to-user")!="false"]
    labels=" ".join(n.get("text","")+" "+n.get("content-desc","") for n in visible)
    assert "LTE" in labels and "Wi-Fi" in labels,labels
    assert "Добавить профиль" in labels or "Загрузка…" in labels,labels
    print("BOTH_HOME_ROUTE_BUTTONS_VISIBLE_WITH_TRUTHFUL_EMPTY_PROFILE")
adb("shell","wm","size","1080x2400")
adb("shell","wm","density","420")
adb("shell","am","start","-n",pkg+"/"+launch)
time.sleep(5)
r=capture("01-home-two-routes")
confirm(r)
# Check compact layout and font scaling; scroll to route controls if necessary.
adb("shell","wm","size","720x1280")
adb("shell","wm","density","320")
adb("shell","settings","put","system","font_scale","1.3")
time.sleep(4)
r=capture("02-compact-large-text")
for i in range(3):
    labels=" ".join(n.get("text","")+" "+n.get("content-desc","") for n in r.iter("node"))
    if "LTE" in labels and "Wi-Fi" in labels:break
    adb("shell","input","swipe","360","1030","360","350","450")
    r=capture("02-compact-large-text")
confirm(r)
adb("shell","settings","put","system","font_scale","1.0")
adb("shell","wm","size","1080x2400")
adb("shell","wm","density","420")
time.sleep(3)
r=capture("03-home-standard")
# Use actual Wi-Fi configuration entry; do not activate any service.
for n in r.iter("node"):
    label=n.get("text","")+" "+n.get("content-desc","")
    if "Добавить профиль" in label:
        import re
        x1,y1,x2,y2=map(int,re.findall(r"\d+",n.get("bounds","")))
        adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
        break
else:raise AssertionError("Missing import navigation")
time.sleep(3)
r=capture("04-home-to-settings")
labels=" ".join(n.get("text","")+" "+n.get("content-desc","") for n in r.iter("node"))
assert "Настройки" in labels or "AmneziaWG" in labels,labels
print("WIFI_HOME_EMPTY_PROFILE_OPENS_SETTINGS_PASS")
