#!/usr/bin/env python3
"""Real Android x86 source UI evidence, offline synthetic profiles, no tunnel."""
import pathlib,subprocess,time,xml.etree.ElementTree as ET,re,sys,base64,struct,shlex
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
 w,h=struct.unpack('>II',data[16:24]);print('actual screenshot',name,w,h)

 return r
def labels(r):return " ".join(n.get("text","")+" "+n.get("content-desc","")+" "+n.get("state-desc","") for n in r.iter("node"))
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
shell("wm","size","1080x2340");shell("wm","density","420");time.sleep(2)
shell("cmd","locale","set-app-locales",pkg,"--user","0","--locales","ru-RU",check=False)
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(5)
r=scan("01-home-ru-fresh")
assert struct.unpack('>II',(out/'01-home-ru-fresh.png').read_bytes()[16:24])[1]>=2200,"Tall AVD resolution did not take effect"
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
 if low:
  # The CTA alone is not enough: preserve its enclosing glass padding, so the
  # rounded plate cannot be clipped flush by the viewport or navigation.
  assert viewport.get("scrollable")=="false" and 8*scale<=vy2-y2<=48*scale,(n.attrib,viewport.attrib)
 return n
check_primary(r,"Настроить Wi-Fi")
print("AWG_ADAPTIVE_SINGLE_PRIMARY_FRESH_AND_LOW_PANEL_PASS")
# Begin 230 physical px (87dp) inside right boundary, clearly beyond OS gesture inset.
# This is an actual pointer gesture, not a settings navigation shortcut.
(out/"navigation-mode.txt").write_bytes(shell("settings","get","secure","navigation_mode"))
(out/"window-insets.txt").write_bytes(shell("dumpsys","window","displays",check=False))
(out/"back-gesture-scale.txt").write_bytes(shell("settings","get","secure","back_gesture_inset_scale_right",check=False))
# No accidental settings opening from tap, vertical drag or subthreshold
# horizontal pull. Use the same actual artwork body as the intended gesture.
adb("logcat","-c",check=False)
shell("input","tap","850","1000");r=scan("01b-artwork-tap-stays-home");check_primary(r,"Настроить Wi-Fi")
shell("input","swipe","850","900","850","1200","350");r=scan("01c-artwork-vertical-stays-home");check_primary(r,"Настроить Wi-Fi")
shell("input","swipe","850","1000","820","1000","350");r=scan("01d-artwork-tiny-pull-stays-home");check_primary(r,"Настроить Wi-Fi")
(out/"gesture-negative-logcat.txt").write_bytes(adb("logcat","-d","-s","UIProof369",check=False))
print("AWG_ARTWORK_TAP_VERTICAL_SHORT_PULL_NO_OPEN_PASS")
def motion_swipe371(name,x1,x2,opening):
 adb("logcat","-c",check=False)
 proc=subprocess.Popen(["adb","shell","input","swipe",str(x1),"1000",str(x2),"1000","1600"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 time.sleep(.42)
 data=adb("exec-out","screencap","-p");(out/(name+"-mid.png")).write_bytes(data)
 output=proc.communicate(timeout=10)[0]
 assert proc.returncode==0,output
 time.sleep(.8)
 log=adb("logcat","-d","-s","UIProof371Motion",check=False).decode(errors="replace")
 (out/(name+"-motion.txt")).write_text(log)
 sheet=[tuple(map(float,x)) for x in re.findall(r"sheet hidden=([0-9.]+) x=([0-9.]+) width=([0-9.]+) alpha=([0-9.]+) blur=([0-9.]+)",log)]
 home=[tuple(map(float,x)) for x in re.findall(r"home hidden=([0-9.]+) alpha=([0-9.]+) blur=([0-9.]+)",log)]
 assert len(sheet)>=2 and len(home)>=2,(sheet,home)
 assert all(alpha==1.0 and blur==0.0 and abs(x-width*h)<2 for h,x,width,alpha,blur in sheet),sheet
 assert any(.25*width<x<.85*width for h,x,width,alpha,blur in sheet),sheet
 assert any(alpha<.96 and blur>3 for h,alpha,blur in home),home
 assert (sheet[0][0]-sheet[-1][0]>.15 if opening else sheet[-1][0]-sheet[0][0]>.15),sheet
 print("actual motion direction",name,"sheet frames",len(sheet),"home frames",len(home),"hidden",sheet[0][0],sheet[-1][0])
motion_swipe371("02-motion-opening",850,280,True)
r=scan("02-horizontal-root-settings")
(out/"gesture-proof-logcat.txt").write_bytes(adb("logcat","-d","-s","UIProof369",check=False))
assert "Подключения" in labels(r),labels(r)
print("AWG_RIGHT_INSET_SWIPE_PASS")
# Actual interior left-to-right swipe, not Android edge Back.
motion_swipe371("02b-motion-closing",270,850,False)
r=scan("02b-settings-return-home")
print("AWG371_ACTUAL_RIGHT_SLIDE_BOTH_DIRECTIONS_HOME_ONLY_BLUR_OPAQUE_SHEET_PASS")
check_primary(r,"Настроить Wi-Fi")
assert "Подключения" not in labels(r),labels(r)
assert tap("Настройки"),labels(tree());r=scan("02c-settings-reopened")
# A tap and tiny horizontal gesture must not dismiss.
shell("input","swipe","270","1000","300","1000","350");r=scan("02d-settings-tiny-pull")
assert "Подключения" in labels(r),labels(r)
assert tap("Настроить"),labels(tree());r=scan("02e-opaque-connections")
assert "Ключ подключения Wi-Fi" in labels(r),labels(r)
# The covered root must not be visible to accessibility.
assert "Авто-LTE" not in labels(r),labels(r)
shell("input","keyevent","4");r=scan("02f-root-after-dialog")
assert seek("Диагностика"),labels(tree());r=scan("02g-clean-journal")
assert "Перед отправкой проверьте" not in labels(r),labels(r)
assert "Скопировать" in labels(r) and "Сохранить" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("02h-root-after-journal")
assert "Подключения" in labels(r),labels(r)
print("AWG370_ACTUAL_REVERSE_SWIPE_DIALOG_AND_CLEAN_JOURNAL_PASS")

shell("input","swipe","540","900","540","1700","400");r=scan("03-settings-vertical-does-not-dismiss")
assert "Подключения" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("04-system-back-home")
check_primary(r,"Настроить Wi-Fi")
assert tap("Настройки"),labels(tree());r=scan("05-gear-root-settings")
assert "Подключения" in labels(r),labels(r)
# Actual OS edge owns Android Back; do not confuse this with the in-app swipe.
assert (out/"navigation-mode.txt").read_text().strip()=="2","Expected gestural navigation on proof emulator"
shell("input","swipe","1077","900","730","900","420");r=scan("06-gear-back-home")
assert "Настроить Wi-Fi" in labels(r) and "Подключения" not in labels(r),labels(r)
print("AWG_ACTUAL_SYSTEM_EDGE_BACK_PASS")
n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
# A horizontal drag beginning inside the low primary cannot be stolen by the
# settings gesture. Drag past the view then inspect the same home again.
shell("input","swipe",str(x2-30),str((y1+y2)//2),"10",str((y1+y2)//2),"350")
r=scan("06b-primary-drag-keeps-home");n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
# Reverse and vertical drags also cannot be interpreted as a tap.
shell("input","swipe",str(x1+30),str((y1+y2)//2),str(x2-30),str((y1+y2)//2),"250")
r=scan("06c-primary-reverse-drag-keeps-home");n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
shell("input","swipe",str((x1+x2)//2),str((y1+y2)//2),str((x1+x2)//2),str(y1-180),"300")
r=scan("06d-primary-vertical-drag-keeps-home");n=check_primary(r,"Настроить Wi-Fi");x1,y1,x2,y2=bounds(n)
print("AWG_PRIMARY_DRAG_NOT_STOLEN_PASS")
print("AWG371_ACTUAL_PRIMARY_DRAG_GUARD_BOTH_DIRECTIONS_AND_VERTICAL_PASS")
# The margin is the same actual primary action, not an icon or tiny label.
shell("input","tap",str(x1+15),str((y1+y2)//2));r=scan("07-settings-from-primary")
assert "Подключения" in labels(r) and ("Ключ подключения Wi-Fi" in labels(r) or "Ключ подключения LTE" in labels(r)),labels(r)
assert "Параметры обновлений" not in labels(r),labels(r)
print("AWG_SETTINGS_HORIZONTAL_GEAR_BACK_VERTICAL_GESTURES_PASS")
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
assert "Разблокировать" in labels(r) and "Не подключено" in labels(r),labels(r)
assert "Разблокировать LTE" not in labels(r) and "Разблокировать Wi-Fi" not in labels(r),labels(r)
check_primary(r,"Разблокировать")
print("AWG_PHOTO_HOME_NATIVE_ROUTE_STATE_PASS")
print("AWG_SYNTHETIC_OFFLINE_PROFILE_IMPORT_PERSISTENCE_UI_PASS")
# Render actual live-state UI through the proof-only DEBUG receiver. No VPN
# service is activated; no real connected claim is inferred from this test.
def inject(wifi,lte,global_status,managed=False,wait=2):
 result=shell("am","broadcast","-n",pkg+"/org.olcbox.app.ui.activities.UiStateFixture369",
     "-a","org.olcbox.app.proof.UI_STATE_369","--es","wifi",wifi,"--es","lte",lte,
     "--es","global",global_status,"--ez","managed",str(managed).lower()).decode()
 assert "result=369" in result,result
 time.sleep(wait)
def assert_active371(r,route=None,scale=2.625):
 n=check_primary(r,"Отключить",scale=scale)
 assert "Подключено" not in labels(n) and not any(x.get("text","").strip() not in ("","Отключить") for x in n.iter("node")),labels(n)
 header="Подключено"+(" · "+route if route else "")
 assert sum(x.get("text")==header for x in r.iter("node"))==1,labels(r)
 assert any(re.fullmatch(r"(?:\d{2}:){1,2}\d{2}",x.get("text","").strip()) for x in r.iter("node")),labels(r)
def simulated(name,wifi,lte,global_status,label,route=None,active=False,managed=False):
 inject(wifi,lte,global_status,managed);r=scan(name)
 if managed or label=="Отключаем…":
  nodes=[n for n in r.iter("node") if n.get("content-desc")==label]
  assert len(nodes)==1,labels(r)
  # Compose exposes content-description, clickable parent and button role as
  # distinct accessibility nodes with the same actual bounds. Check the real
  # touch target rather than assuming the description node owns disabled state.
  same=[n for n in r.iter("node") if n.get("bounds")==nodes[0].get("bounds")]
  assert any(n.get("enabled")=="false" for n in same) and not any(n.get("clickable")=="true" and n.get("enabled")=="true" for n in same),[n.attrib for n in same]
 else:
  check_primary(r,label,low=False)
  if route:
   assert route in labels(r),labels(r)
 if active:assert_active371(r,route)
 else:assert not any(n.get("text","").strip().startswith("Подключено") for n in r.iter("node")),labels(r)
 return r
# Observe the real Compose visual target while using the same DEBUG synthetic
# global/owner state injector. A finite sequence must hold forever until proof.
# The standard-animation proof must not silently run on a reduced-motion AVD.
# Record actual settings before and after the disposable emulator adjustment.
animation_keys=("window_animation_scale","transition_animation_scale","animator_duration_scale")
before={k:shell("settings","get","global",k).decode().strip() for k in animation_keys}
for k in animation_keys:shell("settings","put","global",k,"1")
time.sleep(2)
after={k:shell("settings","get","global",k).decode().strip() for k in animation_keys}
(out/"portal-animation-scales.txt").write_text(str((before,after)))
assert all(float(v)==1.0 for v in after.values()),after
adb("logcat","-c",check=False)
inject("Starting","Off","Connecting",wait=0)
start=time.monotonic()
for i in range(10):
 data=adb("exec-out","screencap","-p")
 (out/f"portal-sequence-{i:02d}-{round((time.monotonic()-start)*1000):04d}ms.png").write_bytes(data)
 if time.monotonic()-start>5:break
 time.sleep(.16)
r=scan("portal-pending-hold");check_primary(r,"Отмена",low=False)
assert "Подключено" not in labels(r),labels(r)
def portal_logs():
 return adb("logcat","-d","-s","System.out",check=False).decode(errors="replace")
def portal_frames(log,phase):
 return re.findall(r"UIProof371 frame=(\w+) phase="+phase+r" visible=true blocked=false",log)
log=portal_logs();(out/"portal-frame-logcat.txt").write_text(log);frames=portal_frames(log,"Connecting")
assert "First" in frames and "Second" in frames and "Hold" in frames and "On" not in frames,(frames,log[-6000:])
assert frames.index("First")<frames.index("Second")<frames.index("Hold"),frames
time.sleep(3)
r=scan("portal-pending-hold-later");check_primary(r,"Отмена",low=False)
assert portal_frames(portal_logs(),"Connecting")==frames,"Vignette restarted while waiting"
assert tap("Настройки"),labels(tree());r=scan("portal-pending-hidden-by-settings")
assert "Подключения" in labels(r),labels(r)
shell("input","swipe","270","1000","850","1000","360");r=scan("portal-pending-reopened-hold");check_primary(r,"Отмена",low=False)
after_reopen=portal_frames(portal_logs(),"Connecting")
assert after_reopen.count("First")==frames.count("First") and after_reopen.count("Second")==frames.count("Second") and after_reopen[-1]=="Hold",after_reopen
inject("Off","Off","Disconnected");r=scan("portal-cancel-off");check_primary(r,"Разблокировать")
inject("Active","Off","Connecting");inject("Active","Off","Error")
r=scan("portal-failed-off")
assert "Подключено" not in labels(r),labels(r)
check_primary(r,"Отключить")
assert "Подробности" in labels(r) and "Девять жизней" not in labels(r),labels(r)
assert tap("Подробности"),labels(tree());r=scan("portal-failed-details-dialog")
assert "Подробности" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("portal-failed-details-return");check_primary(r,"Отключить")
# Actual user screenshot: held LTE ownership while the physical device is Wi-Fi.
# It must remain a truthful stop action, with the low fully visible plate.
inject("Off","Held","Error");r=scan("portal-lte-held-failure-low-cta")
check_primary(r,"Отключить")
assert "LTE" in labels(r) and "Подробности" in labels(r) and "Подключено" not in labels(r) and "Девять жизней" not in labels(r),labels(r)
# Once ownership is truly gone, the ready physical Wi-Fi route can retry.
inject("Off","Off","Error");r=scan("portal-failed-unowned-wifi-retry-low-cta")
check_primary(r,"Разблокировать")
assert "Подробности" in labels(r) and "Подключено" not in labels(r),labels(r)
inject("Off","Off","Disconnected")
print("AWG371_ACTUAL_FAILED_HELD_STOP_UNOWNED_RETRY_FIXED_LOW_PRIMARY_DETAILS_PASS")
inject("Active","Off","Connected");r=scan("portal-global-on");check_primary(r,"Отключить",low=False)
assert "Подключено" in labels(r),labels(r)
inject("Active","Off","Reconnecting");r=scan("portal-proof-lost");check_primary(r,"Отмена",low=False)
assert "Подключено" not in labels(r),labels(r)
inject("Active","Off","Stopping");r=scan("portal-stopping-off")
assert "Подключено" not in labels(r),labels(r)
inject("Off","Off","Disconnected")
log=portal_logs();(out/"portal-frame-logcat.txt").write_text(log)
assert "Off" in portal_frames(log,"Disconnected") and "Off" in portal_frames(log,"Failed") and "Off" in portal_frames(log,"Stopping"),log[-4000:]
assert "On" in portal_frames(log,"Connected") and "On" not in portal_frames(log,"Reconnecting"),log[-4000:]
# Separate actual reduced-motion setting; a real pending phase may go
# straight to Hold, never On. A fresh activity reads the system scale.
shell("settings","put","global","animator_duration_scale","0")
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(3)
adb("logcat","-c",check=False)
inject("Starting","Off","Connecting")
r=scan("portal-reduced-motion-hold");check_primary(r,"Отмена",low=False)
reduced=portal_logs();(out/"portal-reduced-motion-logcat.txt").write_text(reduced)
reduced_frames=portal_frames(reduced,"Connecting")
assert "Hold" in reduced_frames and "On" not in reduced_frames and "First" not in reduced_frames and "Second" not in reduced_frames,(reduced_frames,reduced[-5000:])
inject("Off","Off","Disconnected")
print("AWG371_ACTUAL_REDUCED_MOTION_HOLD_WITHOUT_ON_PASS")
for k,v in before.items():
 if v=="null":shell("settings","delete","global",k,check=False)
 else:shell("settings","put","global",k,v,check=False)
print("AWG371_ACTUAL_PORTAL_BOUNDED_HOLD_CANCEL_FAILURE_AND_CONFIRMED_ON_PASS")
simulated("12c-wifi-owner-before-global-proof","Active","Off","Connecting","Отмена","Wi-Fi")
simulated("12d-wifi-global-proof","Active","Off","Connected","Отключить","Wi-Fi",True)
assert tap("Настройки"),labels(tree());r=scan("12d2-active-root-settings")
assert tap("Настроить"),labels(tree());r=scan("12d3-active-key-replacement-hint")
assert "Отключите VPN, чтобы заменить ключ." in labels(r) and "Отключите Wi-Fi на главном экране" not in labels(r),labels(r)
assert "Ключ подключения Wi-Fi" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("12d4-settings-return-from-connections")
shell("input","keyevent","4");r=scan("12d5-active-home-return")
assert_active371(r,"Wi-Fi")
print("AWG371_ACTUAL_VPN_KEY_REPLACEMENT_HINT_PASS")

simulated("12e-wifi-owner-lost-proof","Held","Off","Reconnecting","Отключить","Wi-Fi")
# The real emulator physical network is Wi-Fi; owned LTE must still remain
# the displayed/cancellable route. Then verify stale Connected cannot turn green.
simulated("12f-lte-owner-on-wifi","Off","Starting","Connecting","Отмена","LTE")
simulated("12g-lte-global-proof","Off","Active","Connected","Отключить","LTE",True)
simulated("12g2-global-connected-unknown-route","Off","Off","Connected","Отключить",None,True)
print("AWG371_ACTUAL_ACTIVE_ROUTE_HEADER_SINGLE_STOP_NO_SUBTITLE_PASS")

simulated("12h-lte-reconnecting","Off","Active","Reconnecting","Отмена","LTE")
simulated("12i-ambiguous-owners","Active","Active","Connected","Отмена")
simulated("12j-global-stopping","Active","Off","Stopping","Отключаем…")
simulated("12k-system-managed","Off","Off","Disconnected","Управляется системой",managed=True)
inject("Off","Off","Disconnected");r=scan("12l-synthetic-reset");check_primary(r,"Разблокировать")
print("AWG_ACTUAL_COMPOSE_SYNTHETIC_WIFI_LTE_TRANSITION_PROOF_PASS")
# Normal shorter viewport also has a complete touch target; scroll only if the
# image's approved aspect ratio plus actual panel text genuinely requires it.
shell("am","force-stop",pkg);shell("wm","size","1080x1920");shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("12b-normal-short-home")
assert struct.unpack('>II',(out/'12b-normal-short-home.png').read_bytes()[16:24])[1]==1920
for _ in range(3):
 if "Разблокировать" in labels(r):break
 shell("input","swipe","540","1450","540","500","400");r=scan("12b-normal-short-home")
check_primary(r,"Разблокировать")
# The previous root gesture failed on the actual 1920-high screen. Repeat the
# same intentional interior swipe on the final art-specific target here.
shell("input","swipe","850","1000","280","1000","360");r=scan("12m-short-art-settings")
(out/"gesture-proof-logcat-short.txt").write_bytes(adb("logcat","-d","-s","UIProof369",check=False))
assert "Подключения" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("12n-short-art-back");check_primary(r,"Разблокировать")
print("AWG_SHORT_ARTWORK_SWIPE_AND_FULL_PLATE_PASS")
# Keep configured profile, capture same exact UI in compact/large font and dark.
shell("am","force-stop",pkg)
shell("wm","size","720x1280");shell("wm","density","320")
shell("settings","put","system","font_scale","1.3")
shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("13-compact-large-text")
assert struct.unpack('>II',(out/'13-compact-large-text.png').read_bytes()[16:24])==(720,1280)
for _ in range(4):
 if "Разблокировать" in labels(r):break
 shell("input","swipe","360","1030","360","350","450");r=scan("13-compact-large-text")
check_primary(r,"Разблокировать",scale=2)
print("AWG_COMPACT_LARGE_TEXT_HOME_PASS")
shell("input","swipe","540","600","180","600","360");r=scan("13b-compact-art-settings")
assert "Подключения" in labels(r),labels(r)
shell("input","keyevent","4");r=scan("13c-compact-art-back");check_primary(r,"Разблокировать",scale=2)
print("AWG_COMPACT_ARTWORK_SWIPE_AND_FULL_PLATE_PASS")
inject("Off","Held","Error");r=scan("portal-compact-large-font-held-failure")
check_primary(r,"Отключить",scale=2)
assert "Подробности" in labels(r) and "LTE" in labels(r) and "Девять жизней" not in labels(r),labels(r)
inject("Off","Off","Disconnected");r=scan("portal-compact-large-font-retry")
check_primary(r,"Разблокировать",scale=2)
print("AWG371_ACTUAL_COMPACT_LARGE_FONT_FAILURE_PRIMARY_LOW_PASS")
inject("Active","Off","Connected");r=scan("portal-compact-large-font-active-wifi")
assert_active371(r,"Wi-Fi",scale=2)
inject("Off","Active","Connected");r=scan("portal-compact-large-font-active-lte")
assert_active371(r,"LTE",scale=2)
inject("Off","Off","Disconnected")
print("AWG371_ACTUAL_COMPACT_LARGE_FONT_ACTIVE_ROUTE_SINGLE_STOP_PASS")


shell("settings","put","system","font_scale","1.0")
shell("wm","size","1080x2340");shell("wm","density","420")
shell("cmd","uimode","night","yes",check=False);shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(4)
r=scan("14-dark-home-configured");check_primary(r,"Разблокировать")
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
# The release keeps only the formerly installed LTE component. Inspect the
# actual shade on this disposable emulator, never tap the tile or affect the
# owner's shade. Restore the emulator's initial placement after the probe.
shell("input","keyevent","4");time.sleep(2)
component=pkg+"/org.olcbox.app.vpn.service.engine.ObhodusLteTileLab"
original_tiles=shell("settings","get","secure","sysui_qs_tiles").decode().strip()
try:
 shell("cmd","statusbar","add-tile",component,check=False);time.sleep(2)
 result=shell("settings","put","secure","sysui_qs_tiles",shlex.quote("internet,custom("+component+")"),check=False);print("shade placement",result.decode().strip());time.sleep(2)
 print("actual tile setting",shell("settings","get","secure","sysui_qs_tiles",check=False).decode().strip())
 shell("cmd","statusbar","expand-settings",check=False);time.sleep(3)
 r=scan("17-shade-single-universal-tile")
 if "Обходус" in labels(r):
  print("AWG_ACTUAL_EMULATOR_UNIVERSAL_TILE_VISIBLE_PASS")
  inject("Active","Off","Connected");r=scan("18-shade-synthetic-active-owner")
  shade_active="Обходус" in labels(r)
  inject("Off","Active","Reconnecting");r=scan("19-shade-synthetic-lte-reconnecting")
  if shade_active and "Обходус" in labels(r):print("AWG_ACTUAL_EMULATOR_TILE_SYNTHETIC_LIFECYCLE_CAPTURED")
  else:print("AWG_EMULATOR_SHADE_SYNTHETIC_STATE_PRESENTATION_UNAVAILABLE")
 else:
  print("AWG_EMULATOR_SHADE_TILE_PRESENTATION_UNAVAILABLE_MANIFEST_PROOF_REMAINS")
finally:
 inject("Off","Off","Disconnected")
 shell("cmd","statusbar","collapse",check=False)
 if original_tiles=="null":shell("settings","delete","secure","sysui_qs_tiles",check=False)
 else:shell("settings","put","secure","sysui_qs_tiles",shlex.quote(original_tiles),check=False)

(out/"NOTICE.txt").write_text("Real Android x86 test app via actual home/gear/swipe/back/system file picker; synthetic profile is local only; no VPN activated or external traffic. Live UI states are synthetic flow publications in a proof-only debug receiver, never actual VPN activation. Native routing separately tested in Go; physical Pixel and real connected tunnel remain unverified.")
