#!/usr/bin/env python3
"""Real Android x86 source UI evidence, offline synthetic profiles, no tunnel."""
import pathlib,subprocess,time,xml.etree.ElementTree as ET,re,sys,base64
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
 (out/(name+".png")).write_bytes(adb("exec-out","screencap","-p"))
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
assert "Свобода в одном шаге" in labels(r),labels(r)
assert "Настроить LTE" in labels(r) and "Настроить Wi-Fi" in labels(r),labels(r)
print("AWG_RUSSIAN_FRESH_HOME_CTA_PASS")
assert tap("Настроить Wi-Fi")
r=scan("02-settings-from-home")
assert "Настройки" in labels(r) or "AmneziaWG" in labels(r),labels(r)
print("AWG_WIFI_HOME_CTA_NAVIGATION_PASS")
assert seek("Параметры обновлений")
r=scan("03-update-options")
assert seek("Подключить каталог")
r=scan("04-catalog-dialog")
assert "Каталог обновлений" in labels(r),labels(r)
tap("Отмена")
# Synthetic offline profile, official format; no actual connection is ever initiated.
key=base64.b64encode(bytes(range(1,33))).decode()
pub=base64.b64encode(bytes(range(97,129))).decode()
fixture=pathlib.Path("/tmp/awg-363-synthetic.conf")
fixture.write_text(f"[Interface]\nPrivateKey = {key}\nAddress = 10.77.0.2/32\nDNS = 10.77.0.1\nJc = 2\nJmin = 32\nJmax = 64\nS1 = 7\nS2 = 11\nH1 = 101\nH2 = 102\nH3 = 103\nH4 = 104\n\n[Peer]\nPublicKey = {pub}\nAllowedIPs = 0.0.0.0/0\nEndpoint = 127.0.0.1:51820\n")
shell("mkdir","-p","/sdcard/Download")
adb("push",str(fixture),"/sdcard/Download/awg-363-synthetic.conf")
shell("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Download/awg-363-synthetic.conf",check=False)
# Return to top of settings after advanced dialog.
for _ in range(3):shell("input","swipe","540","650","540","1600","450")
if seek("Добавить профиль"):
 scan("05-profile-file-picker")
 for _ in range(5):
  if tap("awg-363-synthetic.conf"):break
  tap("Загрузки","Downloads")
  tap("Show roots","Показать корневые папки","Open from","Открыть из")
  tap("Загрузки","Downloads")
  time.sleep(2)
 time.sleep(4)
 r=scan("06-profile-import-result")
 if "Профиль сохранён" in labels(r) or "Профиль готов" in labels(r):
  shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
  r=scan("07-home-ru-profile-configured")
  assert "Разблокировать Wi-Fi" in labels(r),labels(r)
  print("AWG_SYNTHETIC_OFFLINE_PROFILE_CONFIGURED_HOME_PASS")
 else:
  print("AWG_SYNTHETIC_OFFLINE_PROFILE_IMPORT_UI_UNCONFIRMED")
else:print("AWG_SYNTHETIC_IMPORT_PICKER_UNCONFIRMED")
# Separate compact test (no route activation).
shell("am","force-stop",pkg)
shell("wm","size","720x1280");shell("wm","density","320")
shell("settings","put","system","font_scale","1.3")
shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("08-compact-large-text")
for _ in range(4):
 if "LTE" in labels(r) and "Wi-Fi" in labels(r):break
 shell("input","swipe","360","1030","360","350","450");r=scan("08-compact-large-text")
assert "LTE" in labels(r) and "Wi-Fi" in labels(r),labels(r)
print("AWG_COMPACT_LARGE_TEXT_HOME_PASS")
shell("settings","put","system","font_scale","1.0")
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","uimode","night","yes",check=False);shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
scan("09-dark-home")
shell("cmd","uimode","night","no",check=False)
(out/"NOTICE.txt").write_text("Real x86_64 Android emulator UI source render; no live VPN or external test traffic. Synthetic localhost config only. ARM64 release is separately verified; live Pixel energy, speed and media remain unverified.")
