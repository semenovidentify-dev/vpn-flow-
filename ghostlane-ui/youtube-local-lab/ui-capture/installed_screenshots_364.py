#!/usr/bin/env python3
"""Real screen captures of the exact signed APK. Synthetic local fixture; never connect VPN."""
from pathlib import Path
import re,shlex,subprocess as sp,time,urllib.parse,xml.etree.ElementTree as ET
PKG="org.proofkit.app.vpnflowpixel364"
OUT=Path("ui-artifacts")
OUT.mkdir(exist_ok=True)
def adb(*args,check=True,timeout=35):
    return sp.run(["adb",*args],capture_output=True,check=check,timeout=timeout)
def nodes():
    for _ in range(5):
        d=adb("shell","uiautomator","dump","/sdcard/obhodus364.xml",check=False)
        if d.returncode==0:
            try:return list(ET.fromstring(adb("exec-out","cat","/sdcard/obhodus364.xml").stdout).iter("node"))
            except ET.ParseError:pass
        time.sleep(1)
    raise RuntimeError("UI dump unavailable")
def find(labels,contains=False,wait=12,pkg=PKG):
    if isinstance(labels,str):labels=[labels]
    deadline=time.monotonic()+wait
    while True:
        ns=nodes()
        for n in ns:
            if n.get("package")!=pkg:continue
            if any((l in v if contains else l==v) for l in labels for v in (n.get("text",""),n.get("content-desc",""))):
                return n
        if time.monotonic()>=deadline:return None
        time.sleep(.5)
def center(n):
    x,y,x2,y2=map(int,re.findall(r'\d+',n.get("bounds","")))
    assert x2>x and y2>y
    return (x+x2)//2,(y+y2)//2
def tap(labels,contains=False,optional=False,wait=12):
    n=find(labels,contains,wait)
    if n is None:
        if optional:return False
        raise RuntimeError(f"No control {labels}; nodes: {[(n.get('text'),n.get('content-desc')) for n in nodes() if n.get('package')==PKG]}")
    x,y=center(n);adb("shell","input","tap",str(x),str(y));time.sleep(.8);return True
def ensure(labels,contains=True):
    for l in labels:assert find(l,contains) is not None, f"Missing {l}"
def screen(name,labels):
    ensure(labels)
    img=adb("exec-out","screencap","-p").stdout
    assert img.startswith(b'\x89PNG\r\n\x1a\n') and len(img)>4000
    (OUT/f"{name}.png").write_bytes(img)
    print("ACTUAL_SCREEN",name,len(img))
def launch():
    for name in ("SeasonalLauncherHoliday347","AppActivity"):
        r=adb("shell","am","start","-W","-n",f"{PKG}/org.olcbox.app.{name}",check=False)
        if r.returncode==0 and b"Error:" not in r.stdout and b"Error" not in r.stderr:break
    else:raise RuntimeError("No exact app activity")
    time.sleep(3)
def settings():
    tap(["Настройки","Параметры","Settings"],wait=15)
    ensure(["Только на LTE","Настроить","YouTube без рекламы"])
def scroll_down():
    adb("shell","input","swipe","540","1920","540","760","500")
    time.sleep(.8)
def back():
    adb("shell","input","keyevent","4");time.sleep(.8)
def bundle():
    # A synthetic key used only to populate settings, not to authenticate.
    return "olcrtc-bundle://v1?mts="+urllib.parse.quote("https://my.mts-link.ru/j/100/101",safe="")+"&ktalk="+urllib.parse.quote("https://fixture.ktalk.ru/room-101",safe="")+"&key="+"f"*64+"&name="+urllib.parse.quote("Synthetic fixture",safe="")
def main():
    launch()
    for _ in range(2):tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
    r=adb("shell","am","start","-W","-a","android.intent.action.VIEW","-d",shlex.quote(bundle()),"-p",PKG)
    assert b"Error:" not in r.stdout,r.stdout
    time.sleep(3)
    tap(["Импортировать","Import"],optional=True,wait=2)
    screen("01-home",["Настройки"])
    settings()
    screen("02-settings-top",["YouTube без рекламы","Только по Wi-Fi","Автоматически"])
    # Long permanent texts must not be visible on the minimized card.
    assert find("Обновить YouTube без рекламы",False,1) is None, "Update action visible when switched off"
    assert find(["Обновить стратегии","Последнее обновление","YouTube может видеть ваш реальный IP"],True,1) is None
    assert find("ОДОБРЕНО РОСКОМОБХОДОМ",True,1) is None
    if find("Диагностика",True,2) is None:scroll_down()
    screen("04-settings-bottom",["Диагностика","Панель управления","Статус подключения"])
    assert find("ОДОБРЕНО РОСКОМОБХОДОМ",True,1) is None
    tap("Диагностика",contains=True)
    screen("05-diagnostics",["Диагностика","Скопировать","Сохранить"])
    tap("Сохранить")
    # Document provider is a separate Android system activity, with its own locale.
    # Only use the save control from the verified system UI.
    save=None
    for _ in range(12):
        for n in nodes():
            if n.get("package") in ("com.google.android.documentsui","com.android.documentsui") and any(
                n.get(k,"").casefold() in ("save","сохранить") for k in ("text","content-desc")):
                save=n;break
        if save is not None:break
        time.sleep(1)
    assert save is not None,"Document provider save control unavailable"
    x,y=center(save);adb("shell","input","tap",str(x),str(y))
    report=None
    for _ in range(20):
        files=adb("shell","find","/sdcard/Download","/sdcard/Documents","-name","obhodus-report.txt",check=False).stdout.decode().splitlines()
        for f in files:
            if f.startswith("/sdcard/"):
                data=adb("shell","cat",shlex.quote(f),check=False).stdout.decode(errors="replace")
                if "Power snapshot:" in data:report=data;break
        if report is not None:break
        time.sleep(1)
    assert report is not None,"Saved diagnostic header not found"
    assert re.search(r"Power snapshot: youtube_mode=\w+ process_cpu_ms=\d+ elapsed_realtime_ms=\d+",report)
    assert "35.6.364" in report
    print("OBHODUS_364_EXACT_INSTALLED_PASSIVE_REPORT PASS")
    print("OBHODUS_364_ACTUAL_INSTALLED_UI_SCREENSHOTS_PASS")
    # Verify the enabled preference/held UI offline without starting either
    # native tunnel or contacting any room. Same synthetic fixture only.
    adb("shell","am","force-stop",PKG)
    rooted=adb("root",check=False)
    adb("wait-for-device")
    uid=adb("shell","id","-u").stdout.decode().strip()
    if uid == "0":
        path=f"/data/user/0/{PKG}/shared_prefs"
        owner=adb("shell","stat","-c","%u:%g",f"/data/user/0/{PKG}").stdout.decode().strip()
        assert re.fullmatch(r"\d+:\d+",owner), owner
        xml='<?xml version="1.0" encoding="utf-8" standalone="yes" ?><map><boolean name="enabled" value="true" /></map>'
        command=f"mkdir -p {path}; printf %s {shlex.quote(xml)} > {path}/obhodus_youtube_experiment.xml; chown {owner} {path}/obhodus_youtube_experiment.xml; chmod 660 {path}/obhodus_youtube_experiment.xml; restorecon -F {path}/obhodus_youtube_experiment.xml"
        adb("shell",command)
        launch();settings()
        if find("Обновить YouTube без рекламы",False,2) is None:scroll_down()
        screen("06-enabled-held",["YouTube без рекламы","Обновить YouTube без рекламы"])
        update=find("Обновить YouTube без рекламы",False,2)
        assert update is not None
        # Held/offline button must not be actionable.
        assert update.get("enabled")=="false" or update.get("clickable")=="false"
        services=adb("shell","dumpsys","activity","services",PKG).stdout.decode(errors="replace")
        assert not re.search(r"ServiceRecord[^\n]*OlcboxVpnService",services),"Unexpected VPN in offline held fixture"
        print("OBHODUS_364_SYNTHETIC_ENABLED_HELD PASS")
    else:
        print("OBHODUS_364_SYNTHETIC_ENABLED_HELD SKIP: emulator is not root")

if __name__=="__main__":
    main()
