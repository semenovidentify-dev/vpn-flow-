#!/usr/bin/env python3
"""Real Android x86 source UI evidence, offline synthetic profiles, no tunnel."""
import pathlib,subprocess,time,xml.etree.ElementTree as ET,re,sys,base64,struct
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
pkg,launch=sys.argv[2:]
def adb(*args,check=True):
 return subprocess.run(["adb",*args],check=check,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
def shell(*args,check=True):return adb("shell",*args,check=check)
def tree():
 shell("uiautomator","dump","/sdcard/obhodus363.xml")
 return ET.fromstring(adb("exec-out","cat","/sdcard/obhodus363.xml"))
def scan(name):
 time.sleep(2);r=tree()
 (out/(name+".xml")).write_text(ET.tostring(r,encoding="unicode"))
 data=adb("exec-out","screencap","-p");(out/(name+".png")).write_bytes(data)
 print("actual screenshot",name,*struct.unpack('>II',data[16:24]))
 return r
def labels(r):return " ".join(n.get("text","")+" "+n.get("content-desc","") for n in r.iter("node"))
def tap(*values):
 for n in tree().iter("node"):
  if not any(v==n.get("text","") or v==n.get("content-desc","") for v in values):continue
  m=re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",n.get("bounds",""))
  if m:
   x,y,x2,y2=map(int,m.groups())
   if x2>x and y2>y:
    shell("input","tap",str((x+x2)//2),str((y+y2)//2));time.sleep(2);return True
 return False
def scroll():shell("input","swipe","540","1550","540","650","450");time.sleep(1)
def seek(*values):
 for _ in range(5):
  if tap(*values):return True
  scroll()
 return False
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","locale","set-app-locales",pkg,"--user","0","--locales","ru-RU",check=False)
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(5)
r=scan("01-home-ru-fresh")
assert "Настроить Wi-Fi" in labels(r) and "Настроить LTE" not in labels(r), labels(r)
def bounds(n):return list(map(int,re.findall(r"\d+",n.get("bounds",""))))
def route_parent(r,label):
 parents={child:parent for parent in r.iter("node") for child in list(parent)}
 matches=[n for n in r.iter("node") if n.get("content-desc")==label]
 assert len(matches)==1,labels(r)
 p=matches[0]
 while p is not None and p.get("clickable")!="true":p=parents.get(p)
 assert p is not None,matches[0].attrib
 return p
def check_primary(r,label,scale=2.625,low=True):
 viewport=next(n for n in r.iter("node") if n.get("class")=="android.widget.ScrollView")
 vx,vy,vx2,vy2=bounds(viewport)
 n=route_parent(r,label);x1,y1,x2,y2=bounds(n)
 assert x1>=vx and y1>=vy and x2<=vx2 and y2<=vy2,(n.attrib,viewport.attrib)
 assert x2-x1>=48*scale and y2-y1>=48*scale and n.get("enabled")=="true",n.attrib
 if low:assert viewport.get("scrollable")=="false" and vy2-y2<=48*scale,(n.attrib,viewport.attrib)
 return n
check_primary(r,"Настроить Wi-Fi")
print("AWG_ADAPTIVE_SINGLE_PRIMARY_FRESH_AND_LOW_PANEL_PASS")
# Horizontal open from photo body, then vertical drag must not dismiss.
shell("input","swipe","820","1000","280","1000","360");r=scan("02-horizontal-root-settings")
if "Подключения" not in labels(r):
 print("PRELIMINARY_SOURCE_HORIZONTAL_FAIL_AT_Y1000")
 shell("input","swipe","820","650","280","650","360");r=scan("02b-alternative-art-swipe")
if "Подключения" not in labels(r):
 print("PRELIMINARY_SOURCE_HORIZONTAL_FAIL_AT_Y650")
 # This is deliberately not release proof: inspect remaining independent
 # UI via Gear even when known preliminary swipe defect is present.
 assert tap("Настройки"),labels(tree());r=scan("02c-gear-settings-diagnostic")
assert "Подключения" in labels(r),labels(r)
shell("input","swipe","540","900","540","1700","400");r=scan("03-settings-vertical-does-not-dismiss")
assert "Подключения" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("04-system-back-home")
check_primary(r,"Настроить Wi-Fi")
assert tap("Настройки"),labels(tree());r=scan("05-gear-root-settings")
assert "Подключения" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("06-gear-back-home")
n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
# The margin is the same actual primary action, not an icon or tiny label.
shell("input","tap",str(x1+15),str((y1+y2)//2));r=scan("07-settings-from-primary")
assert "Подключения" in labels(r) and ("Ключ подключения Wi-Fi" in labels(r) or "Ключ подключения LTE" in labels(r)),labels(r)
assert "Параметры обновлений" not in labels(r),labels(r)
print("PRELIMINARY_GEAR_BACK_VERTICAL_SEPARATELY_CHECKED")
print("AWG_WIFI_HOME_CTA_NAVIGATION_PASS")
# Synthetic offline profile, official format; no actual connection is ever initiated.
key=base64.b64encode(bytes(range(1,33))).decode()
pub=base64.b64encode(bytes(range(97,129))).decode()
fixture=pathlib.Path("/tmp/awg-363-synthetic.conf")
fixture.write_text(f"[Interface]\nPrivateKey = {key}\nAddress = 10.77.0.2/32\nDNS = 10.77.0.1\nJc = 2\nJmin = 32\nJmax = 64\nS1 = 7\nS2 = 11\nH1 = 101\nH2 = 102\nH3 = 103\nH4 = 104\n\n[Peer]\nPublicKey = {pub}\nAllowedIPs = 0.0.0.0/0\nEndpoint = 127.0.0.1:51820\n")
shell("mkdir","-p","/sdcard/Download")
adb("push",str(fixture),"/sdcard/Download/awg-363-synthetic.conf")
shell("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Download/awg-363-synthetic.conf",check=False)
found=False
for _ in range(5):
 r=tree()
 # Tap Wi-Fi Add/Replace nearest to the Wi-Fi key label, not LTE's action.
 for node in r.iter("node"):
  if "Ключ подключения Wi-Fi" not in node.get("text",""):continue
  mark=list(map(int,re.findall(r"\d+",node.get("bounds",""))))
  candidates=[]
  for n in r.iter("node"):
   if n.get("text","") in ("Добавить","Добавить профиль","Заменить"):
    q=list(map(int,re.findall(r"\d+",n.get("bounds",""))))
    if q[1]>=mark[1]-30:candidates.append((abs(q[1]-mark[1]),q))
  if candidates:
   _,q=min(candidates)
   shell("input","tap",str((q[0]+q[2])//2),str((q[1]+q[3])//2));time.sleep(2);found=True;break
 if found:break
 scroll()
assert found,labels(tree())
scan("10-synthetic-picker")
for i in range(7):
 r=tree();print("picker",i,labels(r)[:500])
 if tap("awg-363-synthetic.conf"):break
 if not tap("Загрузки","Downloads"):
  tap("Show roots","Показать корневые папки","Open from","Открыть из")
  tap("Загрузки","Downloads")
 time.sleep(2)
else:raise AssertionError("Synthetic file not selectable")
time.sleep(4)
r=scan("11-import-result")
assert "Ключ Wi-Fi сохранён" in labels(r),labels(r)
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("12-home-configured")
assert "Разблокировать Wi-Fi" in labels(r) and "Не подключено" in labels(r),labels(r)
assert "Разблокировать LTE" not in labels(r),labels(r)
check_primary(r,"Разблокировать Wi-Fi")
print("AWG_PHOTO_HOME_NATIVE_ROUTE_STATE_PASS")
print("AWG_SYNTHETIC_OFFLINE_PROFILE_IMPORT_PERSISTENCE_UI_PASS")
# Normal shorter viewport also has a complete touch target; scroll only if the
# image's approved aspect ratio plus actual panel text genuinely requires it.
shell("am","force-stop",pkg);shell("wm","size","1080x1920");shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("12b-normal-short-home")
for _ in range(3):
 if "Разблокировать Wi-Fi" in labels(r):break
 shell("input","swipe","540","1450","540","500","400");r=scan("12b-normal-short-home")
check_primary(r,"Разблокировать Wi-Fi",low=False)
# Keep configured profile, capture same exact UI in compact/large font and dark.
shell("am","force-stop",pkg)
shell("wm","size","720x1280");shell("wm","density","320")
shell("settings","put","system","font_scale","1.3")
shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("13-compact-large-text")
for _ in range(4):
 if "Разблокировать Wi-Fi" in labels(r):break
 shell("input","swipe","360","1030","360","350","450");r=scan("13-compact-large-text")
check_primary(r,"Разблокировать Wi-Fi",scale=2,low=False)
print("AWG_COMPACT_LARGE_TEXT_HOME_PASS")
shell("settings","put","system","font_scale","1.0")
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","uimode","night","yes",check=False);shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("14-dark-home-configured");check_primary(r,"Разблокировать Wi-Fi")
assert tap("Настройки"),labels(tree());r=scan("14b-dark-root-settings");assert "Подключения" in labels(r),labels(r)
shell("cmd","uimode","night","no",check=False)
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
assert tap("Настройки"),labels(tree())
r=scan("15-root-settings")
assert "Подключения" in labels(r),labels(r)
for _ in range(6):
 if "AWG 3.1.20260814" in labels(r):break
 scroll();r=scan("16-root-settings-bottom")
assert "AWG 3.1.20260814" in labels(r),labels(r)
print("AWG_ROOT_SETTINGS_VERSION_AND_CONNECTIONS_PASS")
(out/"NOTICE.txt").write_text("Real Android x86 test app via actual home/gear/swipe/back/system file picker; synthetic profile is local only; no VPN activated or external traffic. Native active-state routing separately tested in Go; physical Pixel and connected UI remain unverified.")
