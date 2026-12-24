#!/usr/bin/env python3
"""Actual Pixel Launcher experiment with an isolated no-route VPN fixture.
No user accounts, room keys, external network requests, production APK or time changes."""
import os,re,sqlite3,subprocess as sp,time,xml.etree.ElementTree as ET
from pathlib import Path
PKG="test.obhodus.seasonal"
OUT=Path("proof-artifacts");OUT.mkdir(exist_ok=True)
def adb(*args,check=True,timeout=60):
    return sp.run(["adb",*args],capture_output=True,check=check,timeout=timeout)
def shell(*args,**kw): return adb("shell",*args,**kw).stdout.decode(errors="replace").strip()
def logs(): return adb("logcat","-d","-s","SeasonalProof:I","*:S").stdout.decode(errors="replace")
def latest(prefix):
    lines=[x for x in logs().splitlines() if prefix in x]
    return lines[-1] if lines else ""
def note(*args):print(*args,flush=True)
def nodes():
    for _ in range(5):
        d=adb("shell","uiautomator","dump","/sdcard/seasonal-proof.xml",check=False,timeout=40)
        if d.returncode==0 and b"dumped" in d.stdout:
            try: return list(ET.fromstring(adb("exec-out","cat","/sdcard/seasonal-proof.xml").stdout).iter("node"))
            except ET.ParseError:pass
        time.sleep(1)
    return []
def find(label,timeout=10,contains=False):
    if isinstance(label,str):label=[label]
    end=time.monotonic()+timeout
    while True:
        for n in nodes():
            fields=[n.get("text",""),n.get("content-desc","")]
            if any(any(a.casefold() in f.casefold() if contains else a.casefold()==f.casefold() for f in fields) for a in label):return n
        if time.monotonic()>end:return None
        time.sleep(.5)
def center(n):
    b=list(map(int,re.findall(r"\d+",n.get("bounds",""))));assert len(b)==4,n.attrib
    return ((b[0]+b[2])//2,(b[1]+b[3])//2)
def tap(n):
    x,y=center(n);shell("input","tap",str(x),str(y));time.sleep(1)
def shot(name):
    p=OUT/(name+".png");p.write_bytes(adb("exec-out","screencap","-p").stdout);note("SCREEN",name,p.stat().st_size)
def home():
    shell("input","keyevent","KEYCODE_HOME");time.sleep(2)
    anr=find(["Pixel Launcher isn't responding","Launcher isn't responding"],2,True)
    if anr is not None:
        close=find(["Close app","Wait"],3,True)
        if close is not None:tap(close)
        shell("input","keyevent","KEYCODE_HOME");time.sleep(3)
def drawer():
    home();shell("input","swipe","540","2100","540","500","500");time.sleep(2)
def drawer_icon():
    drawer()
    for _ in range(4):
        n=find("Seasonal Proof",3,True)
        if n is not None:return n
        shell("input","swipe","540","1800","540","650","500");time.sleep(1)
    return None
def launcher_rows(name, strict=True):
    # Read-only query of the disposable emulator launcher's own database.
    # Predictions do not count as pinned workspace/hotseat application rows.
    base="/data/user/0/com.google.android.apps.nexuslauncher/databases"
    listed=shell("ls","-1",base,check=False).splitlines()
    result=[]
    for db in listed:
        if not db.endswith(".db"):continue
        dst=OUT/(name+"-"+db)
        pull=adb("pull",base+"/"+db,str(dst),check=False)
        if pull.returncode!=0:continue
        for suffix in ["-wal","-shm"]:
            adb("pull",base+"/"+db+suffix,str(dst)+suffix,check=False)
        try:
            con=sqlite3.connect(dst)
            tables=[x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            if "favorites" in tables:
                for row in con.execute("SELECT _id,title,intent,container,screen,cellX,cellY,itemType FROM favorites WHERE title LIKE '%Proof%' OR intent LIKE '%test.obhodus.seasonal%'"):
                    result.append(row)
            con.close()
        except sqlite3.Error as e:note("DB_READ_ERROR",db,str(e))
        finally:
            # Do not expose unrelated launcher metadata in artifacts.
            for suffix in ["","-wal","-shm"]:
                try:Path(str(dst)+suffix).unlink()
                except FileNotFoundError:pass
    (OUT/(name+"-launcher-rows.txt")).write_text(repr(result))
    note("LAUNCHER_ROWS",name,result)
    return result
def app_rows(rows):
    return [r for r in rows if r[3] in (-100,-101) and r[7]==0 and PKG in (r[2] or "")]
def pin_ordinary():
    home()
    if app_rows(launcher_rows("initial-home")):return True
    # Pixel's prediction icons have an outline. Pin one explicitly if offered.
    n=find("Seasonal Proof",3,True)
    if n is not None:
        x,y=center(n);shell("input","swipe",str(x),str(y),str(x),str(y),"900");time.sleep(1)
        shot("00-prediction-menu")
        add=find(["Pin prediction","Pin to home","Add to home screen"],4,True)
        if add is not None:tap(add)
        home()
        if app_rows(launcher_rows("after-pin-prediction")):return True
    for target in [(350,480),(170,820),(540,1100)]:
        n=drawer_icon()
        if n is None:return False
        shot("00-app-drawer-before")
        x,y=center(n)
        result=adb("shell","input","draganddrop",str(x),str(y),str(target[0]),str(target[1]),"1800",check=False)
        note("DRAG",result.returncode,result.stdout.decode(errors="replace"),result.stderr.decode(errors="replace"))
        time.sleep(3);shot("00-drag-result-"+str(target[0]))
        home()
        if app_rows(launcher_rows("after-drag-"+str(target[0]))):return True
    return False
def switch(date,action="proof.date"):
    out=shell("am","broadcast","-n",PKG+"/.Control","-a",action,"--es","date",date)
    assert "Broadcast completed" in out,out
    time.sleep(2)
    line=latest("RECONCILE date=");note("SWITCH",line)
    expect="Holiday" if date<"2027-01-10" else "Normal"
    assert "date="+date in line and "enabled=1" in line and "component="+PKG+"."+expect in line,line
def state():
    shell("am","broadcast","-n",PKG+"/.Control","-a","proof.state")
    time.sleep(.5);return latest("STATE pid=")
def pid():return shell("pidof",PKG,check=False)
def start_activity(alias):
    out=shell("am","start","-W","-n",PKG+"/."+alias)
    assert "Error" not in out,out
    assert find("Seasonal Proof: isolated launcher test",12,True) is not None
def start_vpn():
    b=find("Start isolated VPN",5)
    assert b is not None;tap(b)
    ok=find(["OK","Allow","Connect"],8)
    if ok is not None:tap(ok)
    for _ in range(15):
        if "TUN_OPEN=true" in latest("TUN_OPEN="):return True
        time.sleep(1)
    note("VPN_FIXTURE_UNAVAILABLE",latest("TUN_OPEN="),latest("TUN_FAILED"))
    return False
def pin_stable():
    b=find("Pin stable test shortcut",5)
    if b is None:return False
    tap(b)
    add=find(["Add automatically","Add to Home screen","Add"],10,True)
    if add is not None:tap(add)
    home()
    return find("Stable Proof",8,True) is not None
def alarm_dump(name):
    dump=shell("dumpsys","alarm")
    lines=[x for x in dump.splitlines() if PKG in x or "proof.cutoff" in x]
    (OUT/(name+".txt")).write_text("\n".join(lines))
    note("ALARM_DUMP",name,len(lines))
def pinned_state(label,name):
    home();n=find(label,5,True);shot(name);note("HOME_ICON",label,name,n is not None)
    if n is not None:
        # Capture screenshot and actual icon bounds to compare appearance.
        (OUT/(name+"-bounds.txt")).write_text(n.get("bounds",""))
    return n
def snapshot():
    return "\n".join(logs().splitlines())
if __name__=="__main__":
    launcher=shell("cmd","package","resolve-activity","--brief","-a","android.intent.action.MAIN","-c","android.intent.category.HOME")
    note("ACTUAL_LAUNCHER",launcher)
    (OUT/"launcher.txt").write_text(launcher)
    before_time=shell("date");note("REAL_TIME_BEFORE",before_time)
    adb("root",check=False,timeout=30)
    adb("wait-for-device",timeout=60)
    note("EMULATOR_UID",shell("id"))
    adb("install","seasonal-proof-build/fixture.apk")
    shell("pm","grant",PKG,"android.permission.POST_NOTIFICATIONS",check=False)
    note("FIXTURE_VPN_CONSENT",shell("appops","set",PKG,"ACTIVATE_VPN","allow",check=False))
    adb("logcat","-c")
    # Start on ordinary icon explicitly instead of changing emulator clock.
    switch("2027-01-11")
    pinned=pin_ordinary();note("ORDINARY_PIN_SUCCESS",pinned);shot("01-home-ordinary")
    assert pinned,"Could not create genuine pinned app row; prediction is insufficient"
    initial_rows=app_rows(launcher_rows("ordinary-pin-initial"))
    assert initial_rows,initial_rows
    icon=find("Seasonal Proof",5,True)
    if icon is not None:tap(icon)
    if find("Seasonal Proof: isolated launcher test",5,True) is None:start_activity("Normal")
    vpn_ok=start_vpn();note("TEST_VPN_ACTIVE",vpn_ok,state())
    if not vpn_ok:
        shot("vpn-consent-diagnostic");note("VPN_DIALOG_NODES",[(n.get("text"),n.get("content-desc")) for n in nodes()]);assert vpn_ok,"No-route test VPN fixture did not establish"
    # Prior proof established deep shortcuts disappear with alias changes.
    # Do not create any shortcut this run: only genuine ordinary app pin.
    home()
    initial_pid=pid();note("PID_BEFORE",initial_pid)
    switch("2027-01-09")
    alarm_dump("holiday-alarm")
    after_pid=pid();now_state=state();note("PID_AFTER_HOLIDAY",after_pid,now_state)
    assert initial_pid==after_pid,(initial_pid,after_pid)
    if vpn_ok:assert "TUN_OPEN=true" in now_state,now_state
    time.sleep(5)
    ordinary_after_ui=pinned_state("Seasonal Proof","03-home-ordinary-holiday") is not None
    holiday_rows=launcher_rows("holiday")
    ordinary_after=bool(app_rows(holiday_rows))
    assert ordinary_after and [(r[0],r[3:]) for r in app_rows(holiday_rows)]==[(r[0],r[3:]) for r in initial_rows], (initial_rows,holiday_rows)
    # Launch from ordinary home icon if present, otherwise real app drawer.
    icon=find("Seasonal Proof",2,True) if ordinary_after_ui else drawer_icon()
    assert icon is not None,"enabled holiday alias missing in actual launcher"
    tap(icon);assert find("Seasonal Proof: isolated launcher test",8,True) is not None
    note("LAUNCH_HOLIDAY_ENTRY PASS")
    # Inject cutoff through the exact same receiver as the production one-shot.
    home();switch("2027-01-10","proof.alarm")
    alarm_dump("normal-alarm")
    assert pid()==initial_pid,(pid(),initial_pid)
    normal_state=state();note("STATE_AFTER_CUTOFF",normal_state)
    if vpn_ok:assert "TUN_OPEN=true" in normal_state
    normal_after_ui=pinned_state("Seasonal Proof","05-home-ordinary-normal") is not None
    normal_rows=launcher_rows("cutoff-normal")
    normal_after=bool(app_rows(normal_rows))
    assert normal_after and [(r[0],r[3:]) for r in app_rows(normal_rows)]==[(r[0],r[3:]) for r in initial_rows], (initial_rows,normal_rows)
    assert "receiver=2" in normal_state,normal_state
    note("ORDINARY_PIN_LIFECYCLE",pinned,ordinary_after,normal_after)
    # Simulate missed one-shot with force-stop then nearest normal launch:
    # write only injected date, no device clock, no polling.
    switch("2027-01-09")
    shell("am","broadcast","-n",PKG+"/.Control","-a","proof.store","--es","date","2027-01-10")
    shell("am","force-stop",PKG)
    home(); icon=find("Seasonal Proof",8,True);assert icon is not None
    tap(icon)
    first_visible=find("Seasonal Proof: isolated launcher test",15,True) is not None
    note("MISSED_ALARM_FIRST_LAUNCH_VISIBLE",first_visible)
    if not first_visible:shot("missed-alarm-launch-diagnostic")
    assert first_visible,"First ordinary tap must open stable Activity"
    line=latest("RECONCILE date=")
    assert "date=2027-01-10" in line and "enabled=1" in line and "component="+PKG+".Normal" in line,line
    assert "receiver=2" in state()
    fallback_rows=launcher_rows("missed-alarm-fallback")
    assert [(r[0],r[3:]) for r in app_rows(fallback_rows)]==[(r[0],r[3:]) for r in initial_rows]
    note("MISSED_ALARM_NEAREST_LAUNCH PASS",line)
    # Reboot is intentionally tested separately (VPN expected to stop at reboot).
    switch("2027-01-09")
    (OUT/"pre-reboot-log.txt").write_text(snapshot())
    adb("reboot",timeout=30)
    adb("wait-for-device",timeout=180)
    for _ in range(120):
        if shell("getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    assert shell("getprop","sys.boot_completed")=="1"
    shell("input","keyevent","82");shell("wm","dismiss-keyguard",check=False)
    boot_line=""
    for _ in range(60):
        boot_line=latest("BOOT_SCHEDULE");
        if boot_line:break
        time.sleep(2)
    note("BOOT_RECONCILE",boot_line)
    assert "BOOT_SCHEDULE 2027-01-09" in boot_line,boot_line
    alarm_dump("holiday-after-reboot-alarm")
    start_activity("Holiday")
    switch("2027-01-10","proof.alarm")
    alarm_dump("normal-after-reboot-alarm")
    note("REBOOT_AND_CUTOFF PASS")
    adb("root",check=False,timeout=30);adb("wait-for-device",timeout=60)
    after_reboot=launcher_rows("after-reboot-normal")
    assert [(r[0],r[3:]) for r in app_rows(after_reboot)]==[(r[0],r[3:]) for r in initial_rows]
    note("REAL_TIME_AFTER",shell("date"))
    (OUT/"post-reboot-log.txt").write_text(snapshot())
    note("RESULTS ordinary_pin_persisted="+str(pinned and ordinary_after and normal_after),
         "vpn_tun_open_through_switch="+str(vpn_ok))
