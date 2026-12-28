#!/usr/bin/env python3
"""Actual RC source UI-only x86_64 emulator; no VPN activation, synthetic .conf only."""
import subprocess,time,xml.etree.ElementTree as ET,re,pathlib,sys,base64
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
pkg=sys.argv[2];activity=sys.argv[3]
def run(*a,check=True):return subprocess.run(a,check=check,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
def shell(*a,check=True):return run("adb","shell",*a,check=check)
def tree():
 shell("uiautomator","dump","/sdcard/awgrc-window.xml")
 return ET.fromstring(run("adb","exec-out","cat","/sdcard/awgrc-window.xml"))
def shot(name):
 (out/(name+".png")).write_bytes(run("adb","exec-out","screencap","-p"))
 try:(out/(name+".xml")).write_text(ET.tostring(tree(),encoding="unicode"))
 except Exception:pass
def tap_exact(*labels):
 try:root=tree()
 except Exception:return False
 for n in root.iter("node"):
  if n.get("text","") not in labels and n.get("content-desc","") not in labels:continue
  m=re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",n.get("bounds",""))
  if not m:continue
  x,y,a,b=map(int,m.groups())
  if a>x and b>y:
   shell("input","tap",str((x+a)//2),str((y+b)//2));time.sleep(1.5);return True
 return False
def visible(*texts):
 try:return any(any(t in n.get("text","") or t in n.get("content-desc","") for t in texts) for n in tree().iter("node"))
 except:return False
def open_settings():
 shell("am","start","-n",pkg+"/"+activity);time.sleep(5)
 if not visible("AmneziaWG"):
  if not tap_exact("Настройки","Settings"):
   shell("input","tap","1008","114");time.sleep(2)
 for _ in range(4):
  if visible("AmneziaWG"):return True
  shell("input","swipe","540","1900","540","650","450");time.sleep(1)
 return False
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","locale","set-app-locales",pkg,"--user","0","--locales","ru-RU",check=False)
if not open_settings():
 tap_exact("Разрешить","Allow")
 assert open_settings(),"AWG settings unavailable"
shot("10-awg-settings")
if tap_exact("Подключить каталог","Каталог"):
 shot("11-real-catalog-dialog")
 tap_exact("Отмена","Cancel")
if tap_exact("Обновить Amnezia"):
 shot("12-real-checking-update")
 for _ in range(10):
  if visible("Официальная версия актуальна","Каталог подписанных обновлений","Не удалось проверить","У разработчиков"):break
  time.sleep(2)
 shot("13-real-update-result")
# Generate a clearly nonworking synthetic localhost profile. Never connect.
key=base64.b64encode(bytes(range(1,33))).decode()
pub=base64.b64encode(bytes(range(97,129))).decode()
file=pathlib.Path("/tmp/awg-rc-fixture.conf")
file.write_text(f"[Interface]\nPrivateKey = {key}\nAddress = 10.77.0.2/32\nDNS = 10.77.0.1\nJc = 2\nJmin = 32\nJmax = 64\nS1 = 7\nS2 = 11\nH1 = 101\nH2 = 102\nH3 = 103\nH4 = 104\n\n[Peer]\nPublicKey = {pub}\nAllowedIPs = 0.0.0.0/0\nEndpoint = 127.0.0.1:51820\n")
shell("mkdir","-p","/sdcard/Download")
run("adb","push",str(file),"/sdcard/Download/awg-rc-fixture.conf")
shell("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file:///sdcard/Download/awg-rc-fixture.conf",check=False)
if tap_exact("Импортировать профиль"):
 shot("14-import-picker")
 for _ in range(4):
  # Match visible file row text exactly, never preview-icon content description.
  if tap_exact("awg-rc-fixture.conf"):break
  if not tap_exact("Downloads","Загрузки"):
   tap_exact("Show roots","Показать корневые папки","Open from","Открыть из")
   tap_exact("Downloads","Загрузки")
  time.sleep(2)
 time.sleep(4)
 if not visible("Профиль сохранён","Профиль готов"):
  open_settings()
 shot("15-synthetic-import")
 if visible("Профиль сохранён","Профиль готов"):
  shell("am","force-stop",pkg);time.sleep(1)
  if open_settings() and visible("Профиль готов"):
   shot("16-synthetic-profile-retained")
   print("AWG_SYNTHETIC_OFFLINE_PROFILE_IMPORT_PERSISTENCE_UI_PASS")
  else:print("AWG_SYNTHETIC_PROFILE_PERSISTENCE_UNCONFIRMED")
 else:print("AWG_SYNTHETIC_IMPORT_UI_UNCONFIRMED")
(out/"NOTICE.txt").write_text("Actual Android x86 source UI-only debug render. Only synthetic nonworking localhost config. No VPN active, no real keys, no ARM64 throughput/media/energy test.")
print("AWG_ACTUAL_UPDATER_UI_CAPTURE_DONE")
