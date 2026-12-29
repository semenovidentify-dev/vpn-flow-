"""Retain .11 behavioral cases. Measure the approved raised layout and actual runtime identity."""
from pathlib import Path
import sys
lab=Path(__file__).resolve().parents[1]
s=(lab/'home371/capture_ui371.py').read_text()
def replace(a,b,n=1):
    global s
    assert s.count(a)==n,a
    s=s.replace(a,b)
replace('  assert viewport.get("scrollable")=="false" and 8*scale<=vy2-y2<=48*scale,(n.attrib,viewport.attrib)','''  # The entire status and 16dp bottom inset must fit underneath this CTA.
  screen=max(bounds(x)[3] for x in r.iter("node"))
  ratio=(y1+y2)/(2*screen)
  assert viewport.get("scrollable")=="false" and vy2-y2>=68*scale,(n.attrib,viewport.attrib)
  if screen>=2200:assert .775<=ratio<=.82,(ratio,n.attrib,viewport.attrib)
  else:assert .60<=ratio<=.83,(ratio,n.attrib,viewport.attrib)
  anchor=(screen,scale)
  previous=centers.setdefault(anchor,(y1+y2)/2)
  assert abs(previous-(y1+y2)/2)<=2*scale,(previous,n.attrib,viewport.attrib)
  print("RC37_CTA",label,screen,y1,y2,round(ratio,4))''')
replace('def check_primary(', 'centers={}\ndef check_primary(')
replace('check_primary(r,"Разблокировать")\nassert "Подробности"', 'check_primary(r,"Повторить")\nassert "Подробности"')
replace('"AWG 3.1.20260814" in labels(r)','"Обходус · 37.0.0-rc.1" in labels(r) and "AmneziaWG · версия неизвестна" in labels(r)',2)
replace('assert "Ключ Wi-Fi сохранён" in labels(r),labels(r)','''assert "Ключ Wi-Fi сохранён" in labels(r),labels(r)
for j in range(2):
 shell("input","keyevent","4");r=scan("11-import-return-"+str(j))
 if "Разблокировать" in labels(r):break
check_primary(r,"Разблокировать")
print("RC37_PROFILE_REFRESH_WITHOUT_RESTART_PASS")''')
replace('simulated("12e-wifi-owner-lost-proof","Held","Off","Reconnecting","Отключить","Wi-Fi")','''r=simulated("12e-wifi-owner-lost-proof","Held","Off","Reconnecting","Отключить","Wi-Fi")
assert "Переподключение" in labels(r) and "Ошибка" not in labels(r),labels(r)''')
replace('assert "Подключено" in labels(r),labels(r)','''assert "Подключено" in labels(r),labels(r)
def duration37(r):
 value=next(x.get("text") for x in r.iter("node") if re.fullmatch(r"[0-9]{2}:[0-9]{2}",x.get("text","")))
 m,s=map(int,value.split(":"))
 return 60*m+s
elapsed=duration37(r)
r=scan("portal-global-on-tick")
assert duration37(r)>elapsed
print("RC37_TIMER_ADVANCED_PASS")''')
replace('shell("cmd","uimode","night","no",check=False)','''shell("input","keyevent","4");time.sleep(2)
inject("Active","Off","Connected");r=scan("14c-dark-active");assert_active371(r,"Wi-Fi")
inject("Off","Off","Disconnected")
shell("cmd","uimode","night","no",check=False)''')
s+='''
assert shade_active
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(3)
try:
 shell("svc","wifi","disable");shell("svc","data","disable")
 time.sleep(5)
 r=scan("20-no-network")
 nodes=[n for n in r.iter("node") if n.get("content-desc")=="Нет доступной сети"]
 assert len(nodes)==1 and "Подключено" not in labels(r),labels(r)
 assert any(n.get("enabled")=="false" for n in r.iter("node") if n.get("bounds")==nodes[0].get("bounds"))
finally:
 shell("svc","data","enable");shell("svc","wifi","enable")
print("RC37_NO_NETWORK_DISABLED_PASS")
'''
compile(s,'capture37.py','exec')
Path(sys.argv[1]).write_text(s)
