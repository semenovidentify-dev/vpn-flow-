#!/usr/bin/env python3
"""Actual emulator screenshot driver. Never starts any VPN or sends a real key."""
import subprocess,time,xml.etree.ElementTree as ET,re,pathlib,sys
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
pkg=sys.argv[2];activity=sys.argv[3]
def run(*a,check=True):
 return subprocess.run(a,check=check,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
def shell(*a,check=True):return run("adb","shell",*a,check=check)
def dump():
 shell("uiautomator","dump","/sdcard/awg-window.xml")
 data=run("adb","exec-out","cat","/sdcard/awg-window.xml")
 return ET.fromstring(data)
def screenshot(name):
 # Do not simulate state or alter rendered output.
 (out/(name+".png")).write_bytes(run("adb","exec-out","screencap","-p"))
 try:
  tree=dump()
  (out/(name+".xml")).write_text(ET.tostring(tree,encoding="unicode"))
 except Exception:pass
def tap_text(*labels):
 try:tree=dump()
 except Exception:return False
 for n in tree.iter("node"):
  txt=(n.attrib.get("text","")+" "+n.attrib.get("content-desc","")).casefold()
  if not any(label.casefold() in txt for label in labels):continue
  bounds=n.attrib.get("bounds","")
  m=re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",bounds)
  if not m:continue
  x1,y1,x2,y2=map(int,m.groups())
  if x2>x1 and y2>y1:
   shell("input","tap",str((x1+x2)//2),str((y1+y2)//2));time.sleep(1.2);return True
 return False
def has(*labels):
 try:return any(any(label.casefold() in (n.attrib.get("text","")+" "+n.attrib.get("content-desc","")).casefold() for label in labels) for n in dump().iter("node"))
 except Exception:return False
def swipe(up=True):
 shell("input","swipe","540",str(1900 if up else 600),"540",str(650 if up else 1850),"480");time.sleep(1.0)
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","locale","set-app-locales",pkg,"--user","0","--locales","ru-RU",check=False)
shell("am","start","-n",pkg+"/"+activity);time.sleep(7)
# If Android notification dialog visible, grant on this disposable emulator.
tap_text("Разрешить","Allow")
screenshot("01-home-fresh")
if not tap_text("Настройки","Settings"):
 # The real native-style gear is top-right in the source dashboard. This fallback
 # is grounded in the screenshot/display dimensions, not a synthetic rendering.
 shell("input","tap","1008","114");time.sleep(2)
screenshot("02-settings")
for _ in range(5):
 if has("AmneziaWG"):break
 swipe(True)
screenshot("03-awg-settings")
if not has("AmneziaWG"):
 raise RuntimeError("actual AWG settings not visible; do not claim screenshot")
# Import only an explicitly synthetic profile; no VPN activation.
path=pathlib.Path("/tmp/awg-fixture.conf")
import base64
k=base64.b64encode(bytes(range(1,33))).decode()
pub=base64.b64encode(bytes(range(97,129))).decode()
path.write_text(f"[Interface]\nPrivateKey = {k}\nAddress = 10.77.0.2/32\nDNS = 10.77.0.1\nJc = 2\nJmin = 32\nJmax = 64\nS1 = 7\nS2 = 11\nH1 = 101\nH2 = 102\nH3 = 103\nH4 = 104\n\n[Peer]\nPublicKey = {pub}\nAllowedIPs = 0.0.0.0/0\nEndpoint = 127.0.0.1:51820\n")
shell("mkdir","-p","/sdcard/Download")
run("adb","push",str(path),"/sdcard/Download/awg-fixture.conf")
shell("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Download/awg-fixture.conf",check=False)
if tap_text("Импортировать профиль","Import profile"):
 screenshot("04-system-import-picker")
 for _ in range(3):
  if tap_text("awg-fixture.conf"):break
  if not tap_text("Downloads","Загрузки"):
   tap_text("Show roots","Показать корневые папки","Open from","Открыть из")
   tap_text("Downloads","Загрузки")
  time.sleep(2)
 time.sleep(2)
 screenshot("05-synthetic-import-result")
# Find the real RC update section, including optional signed-catalog URI dialog.
for _ in range(4):
 if has("Подключить каталог","Каталог"):break
 swipe(True)
screenshot("06-update-section")
if tap_text("Подключить каталог","Каталог"):
 screenshot("07-catalog-dialog")
 shell("input","keyevent","KEYCODE_BACK");time.sleep(1)
# Read-only tile presentation: add both tiles to emulator's own shade, never click.
for service in ["ObhodusLteTileLab","ObhodusWifiTileLab"]:
 shell("cmd","statusbar","add-tile",pkg+"/org.olcbox.app.vpn.service.engine."+service,check=False)
shell("cmd","statusbar","expand-settings",check=False);time.sleep(2)
screenshot("08-quick-settings")
# May be on next page; screenshot actual shade after swipe.
shell("input","swipe","887","950","176","950","400");time.sleep(1)
screenshot("09-quick-settings-page2")
(out/"NOTICE.txt").write_text("Actual Android x86_64 emulator screenshots of the exact RC Compose sources in UI-only debug build. No AWG/RTC/VPN activation, no real profile or credentials. ARM64 native tunnel and media/battery behavior are not demonstrated.")
print("AWG_ANDROID_SOURCE_UI_SCREENSHOTS_CAPTURED")
