#!/usr/bin/env python3
"""Actual installed 367 synthetic lifecycle. No real account or room traffic.
Measures process CPU ticks on emulator only, not battery or real-device power.
Wi-Fi validation happens with candidate and YouTube force-stopped. Both app
UIDs remain blocked on non-loopback sockets before and throughout the test;
Android OS validation may continue. Never opens YouTube.
"""
import re,shlex,time,sys,xml.etree.ElementTree as ET
from installed_screenshots_367 import adb,nodes,find,tap,launch,settings,scroll_down,PKG
from final_installed_audit_367 import service_active,offline,permission
from installed_screenshots_367 import back,center

PREF=f"/data/user/0/{PKG}/shared_prefs/obhodus_youtube_experiment.xml"
TAG="OlcboxVpnService"
YOUTUBE="com.google.android.youtube"
ON_BUTTON="Обновить YouTube без рекламы"

def assert_blocked():
    for ip in ("iptables","ip6tables"):
        assert adb("shell",ip,"-C","OUTPUT","!","-o","lo","-j","DROP",check=False).returncode==0
def block():
    for ip in ("iptables","ip6tables"):
        if adb("shell",ip,"-C","OUTPUT","!","-o","lo","-j","DROP",check=False).returncode:
            adb("shell",ip,"-I","OUTPUT","1","!","-o","lo","-j","DROP")
    assert_blocked()
def app_uid(pkg):
    out=adb("shell","pm","list","packages","-U",pkg).stdout.decode(errors="replace")
    matches=re.findall(r"^package:"+re.escape(pkg)+r" uid:(\d+)\s*$",out,re.M)
    assert len(matches)==1, "Unique installed UID required for "+pkg
    uid=int(matches[0])
    assert uid>=10000
    return uid

def app_egress_rules():
    uids={app_uid(PKG),app_uid(YOUTUBE)}
    assert len(uids)==2
    for ip in ("iptables","ip6tables"):
        for uid in sorted(uids):
            rule=("-m","owner","--uid-owner",str(uid),"!","-o","lo","-j","DROP")
            if adb("shell",ip,"-C","OUTPUT",*rule,check=False).returncode:
                adb("shell",ip,"-I","OUTPUT","1",*rule)
            assert adb("shell",ip,"-C","OUTPUT",*rule,check=False).returncode==0
    return uids

def assert_app_blocked():
    for ip in ("iptables","ip6tables"):
        for uid in (app_uid(PKG),app_uid(YOUTUBE)):
            rule=("-m","owner","--uid-owner",str(uid),"!","-o","lo","-j","DROP")
            assert adb("shell",ip,"-C","OUTPUT",*rule,check=False).returncode==0

def unblock_for_os_validation():
    # Keep both app-specific guard rules in place before removing the global
    # offline fixture rule. System connectivity probes may then retain Wi-Fi
    # validation; candidate and YouTube cannot open a non-loopback socket.
    app_egress_rules()
    assert_app_blocked()
    for ip in ("iptables","ip6tables"):
        while adb("shell",ip,"-C","OUTPUT","!","-o","lo","-j","DROP",check=False).returncode==0:
            adb("shell",ip,"-D","OUTPUT","!","-o","lo","-j","DROP")
    assert_app_blocked()
def wait_for(predicate,description,seconds=25):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if predicate(): return
        time.sleep(.5)
    print("FAILED_CHECK",description, "service_active=",service_active(), "pref=",current_pref())
    print("LOCAL_LIFECYCLE_LOG", "\n".join(line for line in logs().splitlines() if any(k in line for k in ("YouTube startup:", "YouTube local engine stopped", "route=youtube_local_only", "YouTube: waiting", "Bound to", "Network monitor", "Network lost", "Network changed")))[-5000:])
    raw=adb("shell","dumpsys","connectivity",check=False).stdout.decode(errors="replace")
    for line in raw.splitlines():
        if "Active default network:" in line or "NetworkAgentInfo{" in line:
            print("EMULATOR_NETWORK",line[:1200])
    raise AssertionError(description)
def logs():
    return adb("logcat","-d","-s",f"{TAG}:D").stdout.decode(errors="replace")
def current_pref():
    r=adb("shell","cat",PREF,check=False)
    if r.returncode:return None
    try:
        for x in ET.fromstring(r.stdout).iter("boolean"):
            if x.get("name")=="enabled":return x.get("value")=="true"
    except ET.ParseError: return None
    return None

def seed_held_without_service():
    # A disposable root emulator only; seeded preference represents a prior
    # enabled setting with no active service. Never writes user data.
    adb("shell","am","force-stop",PKG)
    assert not service_active()
    owner=adb("shell","stat","-c","%u:%g",f"/data/user/0/{PKG}").stdout.decode().strip()
    assert re.fullmatch(r"\d+:\d+",owner)
    xml='<?xml version="1.0" encoding="utf-8" standalone="yes" ?><map><boolean name="enabled" value="true" /></map>'
    path=PREF.rsplit("/",1)[0]
    adb("shell",f"mkdir -p {path}; printf %s {shlex.quote(xml)} > {PREF}; chown {owner} {PREF}; chmod 660 {PREF}; restorecon -F {PREF}")
    assert current_pref() is True
def pid():
    r=adb("shell","pidof",PKG,check=False).stdout.decode().strip().split()
    return int(r[0]) if len(r)==1 and r[0].isdigit() else None
def process_stat():
    p=pid()
    if p is None:return None
    r=adb("shell","cat",f"/proc/{p}/stat",check=False)
    if r.returncode:return None
    raw=r.stdout.decode(errors="replace")
    f=raw[raw.rfind(")")+2:].split()
    # User/system CPU ticks (Linux proc stat fields 14/15), and thread count.
    return p,int(f[11])+int(f[12]),int(f[17])
def background_cpu(label,seconds=10):
    adb("shell","input","keyevent","3")
    time.sleep(2)
    a=process_stat()
    time.sleep(seconds)
    b=process_stat()
    if a and b and a[0]==b[0]:
        assert b[1]>=a[1]
        print(f"EMULATOR_PROCESS_CPU {label} interval_s={seconds} cpu_ticks={b[1]-a[1]} threads_start={a[2]} threads_end={b[2]}")
    else:print(f"EMULATOR_PROCESS_CPU {label} process_changed_or_exited")
def listeners():
    p=pid()
    if not p:return set()
    links=adb("shell","ls","-l",f"/proc/{p}/fd").stdout.decode(errors="replace")
    inodes=set(re.findall(r"socket:\[(\d+)\]",links))
    owned=set()
    for path in ("/proc/net/tcp","/proc/net/tcp6"):
        result=adb("shell","cat",path,check=False)
        if result.returncode:continue
        for line in result.stdout.decode(errors="replace").splitlines()[1:]:
            f=line.split()
            if len(f)>9 and f[3]=="0A" and f[9] in inodes:
                owned.add((f[1],f[9]))
    return owned
def open_settings():
    launch()
    # ElementTree leaves are falsey; existence must be tested explicitly.
    if find("YouTube без рекламы",wait=2) is None:settings()
    if find("YouTube без рекламы",wait=2) is None:scroll_down()
    assert find("YouTube без рекламы",wait=8) is not None, (
        "Settings card missing: " + repr([(n.get("text"),n.get("content-desc")) for n in nodes() if n.get("package")==PKG]))
def card_node():
    # The TextView leaf is always enabled, even when the parent Compose
    # toggleable row is disabled. Read the actual checkable ancestor.
    ns=nodes()
    label=next((x for x in ns if x.get("package")==PKG and x.get("text")=="YouTube без рекламы"),None)
    if label is None:return None
    for n in reversed(ns):
        if n.get("package")==PKG and n.get("checkable")=="true" and any(x is label for x in n.iter("node")):
            return n
    raise AssertionError("Missing checkable YouTube parent: "+repr([
        {k:n.get(k) for k in ("enabled","checkable","checked","clickable","class","bounds")}
        for n in ns if n.get("package")==PKG and any(x is label for x in n.iter("node"))]))
def card_enabled():
    n=card_node()
    return n is not None and n.get("enabled")=="true"
def describe_card(label):
    n=card_node()
    if n is not None:
        print("CARD_STATE",label,{k:n.get(k) for k in ("enabled","checkable","checked","clickable","class","bounds")},flush=True)
    ns=nodes()
    print("SETTINGS_VISIBLE",label,[(x.get("text"),x.get("content-desc"),x.get("enabled"),x.get("checked")) for x in ns if x.get("package")==PKG and any(t in (x.get("text","")+" "+x.get("content-desc","")) for t in ("YouTube","Применяем","Разблокировать","Отключить","VPN","Только на LTE"))],flush=True)
    print("SYSTEM_VPN_DIALOG",[(x.get("package"),x.get("text")) for x in ns if x.get("package") in ("com.android.vpndialogs","com.android.settings")],flush=True)
def enable_from_settings():
    describe_card("before_on_actual_switch")
    deadline=time.monotonic()+15
    while not card_enabled() and time.monotonic()<deadline: time.sleep(.5)
    if not card_enabled():
        describe_card("disabled_after_settle")
        raise AssertionError("367 regression: toggle remained disabled after OFF; reopening must not be required")
    control=card_node()
    assert control is not None and control.get("checked")=="false" and control.get("enabled")=="true"
    x,y=center(control)
    adb("shell","input","tap",str(x),str(y))
    time.sleep(2)
    if any(n.get("package") in ("com.android.vpndialogs","com.android.settings") and n.get("text") in ("OK","ОК","Ok","Allow","Разрешить") for n in nodes()):
        assert permission(True),"Observed VPN permission prompt could not be accepted"
        print("OBHODUS_367_REPEAT_VPN_CONSENT")
    try:
        wait_for(lambda:current_pref() is True,"ON not persisted")
    except AssertionError:
        describe_card("on_not_persisted")
        raise

def wifi_validated():
    raw=adb("shell","dumpsys","connectivity").stdout.decode(errors="replace")
    default=re.search(r"Active default network:\s*(\d+)",raw)
    if not default:return False
    n=default.group(1)
    return any(re.search(r"network\{"+re.escape(n)+r"\}",line,re.I) and
        "Transports: WIFI" in line and "VALIDATED" in line and "NOT_VPN" in line
        for line in raw.splitlines())
def prepare_wifi():
    # Existing app is force-stopped throughout OS validation. No real
    # credentials or room contacts; the app is not running.
    adb("shell","am","force-stop",PKG)
    adb("shell","am","force-stop",YOUTUBE,check=False)
    assert not service_active()
    unblock_for_os_validation()
    adb("shell","cmd","connectivity","airplane-mode","disable")
    adb("shell","svc","data","disable")
    adb("shell","svc","wifi","enable")
    wait_for(wifi_validated,"Emulator never provided a validated physical Wi-Fi",90)
    assert_app_blocked()
    print("OBHODUS_367_VALIDATED_WIFI_APP_UIDS_BLOCKED PASS")
def main():
    offline()
    seed_held_without_service()
    open_settings()
    assert find(ON_BUTTON,wait=10) is not None,"Seeded enabled/held UI missing"
    adb("logcat","-c")
    tap("YouTube без рекламы")
    wait_for(lambda:current_pref() is False,"Cold OFF not persisted")
    wait_for(lambda:find(ON_BUTTON,wait=1) is None,"Update control remained visible after OFF")
    assert not service_active()
    background_cpu("cold_disabled",seconds=30)
    assert not service_active(),"Cold disabled preference created a service"
    assert "YouTube startup:" not in logs(),"Cold disabled preference started runtime"
    p=pid()
    if p:
        maps=adb("shell","cat",f"/proc/{p}/maps").stdout.decode(errors="replace")
        assert "libobhodus_youtube_dpi.so" not in maps,"Cold OFF loaded DPI native library"
    print("OBHODUS_367_COLD_DISABLED_NO_SERVICE_NO_DPI PASS")
    # Positive-control local engine is tested with a unique YouTube UID
    # (real package if installed or synthetic no-code package in disposable
    # emulator). No YouTube launch or candidate non-loopback app sockets.
    assert f"package:{YOUTUBE}" in adb("shell","pm","list","packages",YOUTUBE).stdout.decode().splitlines()
    prepare_wifi()
    for cycle in range(4):
        assert current_pref() is False
        assert_app_blocked()
        if not wifi_validated():
            prepare_wifi()
        assert wifi_validated(),"Physical Wi-Fi validation expired; cannot claim positive-control result"
        open_settings();adb("logcat","-c")
        before=listeners()
        assert_app_blocked()
        assert wifi_validated(),"Wi-Fi not validated immediately before toggle"
        enable_from_settings()
        wait_for(lambda:service_active() and "YouTube startup: local engine ready" in logs(),"No positive local engine start",25)
        wait_for(lambda:"route=youtube_local_only" in logs(),"Local app-only session was not established",25)
        assert_app_blocked()
        active=listeners()-before
        assert active,"No actual app-owned listener observed after native-ready marker"
        print(f"OBHODUS_367_LOCAL_ENGINE_POSITIVE PASS cycle={cycle+1} new_listeners={len(active)}")
        background_cpu(f"local_enabled_{cycle+1}",seconds=15)
        open_settings()
        tap("YouTube без рекламы")
        wait_for(lambda:current_pref() is False,"OFF not persisted")
        # Leave app immediately after the persisted OFF. Service owns cleanup,
        # not the lifecycle of the settings screen or its coroutine.
        adb("shell","input","keyevent","3")
        wait_for(lambda:"YouTube local engine stopped after preference off" in logs(),"Missing independent native-stop completion marker",35)
        wait_for(lambda:not service_active(),"App-only service remained after OFF",35)
        assert not (active & listeners()),"Native listening socket survived disabled state"
        background_cpu(f"local_disabled_{cycle+1}",seconds=30)
        assert not service_active(),"Ghost service after OFF"
        power=adb("shell","dumpsys","power").stdout.decode(errors="replace")
        assert not re.search(r"PARTIAL_WAKE_LOCK[^\n]*Olcbox::VpnWakeLock",power),"VPN partial wake lock survived OFF"
        assert not (active & listeners()),"Old local listener reopened"
        assert_app_blocked()
        print(f"OBHODUS_367_NATIVE_STOP_AND_LISTENER_CLOSED PASS cycle={cycle+1}")
    before=listeners()
    background_cpu("final_disabled_dwell",seconds=60)
    assert current_pref() is False and not service_active(),"Unexpected resurrection during disabled dwell"
    assert listeners()<=before,"Unexpected listener appeared during disabled dwell"
    assert "YouTube startup: local engine ready" not in logs().split("YouTube local engine stopped after preference off")[-1],"Unexpected DPI restart after final OFF"
    power=adb("shell","dumpsys","power").stdout.decode(errors="replace")
    assert not re.search(r"PARTIAL_WAKE_LOCK[^\n]*Olcbox::VpnWakeLock",power)
    assert_app_blocked()
    print("OBHODUS_367_DISABLED_60S_DWELL_NO_RESURRECTION PASS")
    # OFF should survive screen sleep, loss and restoration of the physical
    # network, and a new activity launch without re-enabling the DPI worker.
    adb("logcat","-c")
    adb("shell","input","keyevent","3")
    adb("shell","input","keyevent","223")
    adb("shell","svc","wifi","disable")
    wait_for(lambda:not wifi_validated(),"Wi-Fi did not become unavailable",30)
    time.sleep(20)
    assert current_pref() is False and not service_active(),"OFF resurrected on Wi-Fi loss"
    assert listeners()<=before,"Listener appeared on network loss"
    assert_app_blocked()
    adb("shell","svc","wifi","enable")
    wait_for(wifi_validated,"Wi-Fi did not revalidate after loss",90)
    time.sleep(30)
    assert current_pref() is False and not service_active(),"OFF resurrected when Wi-Fi recovered"
    assert listeners()<=before,"New listener appeared after Wi-Fi recovery"
    assert "YouTube startup:" not in logs(),"DPI startup observed during screen sleep/network transition"
    power=adb("shell","dumpsys","power").stdout.decode(errors="replace")
    assert not re.search(r"PARTIAL_WAKE_LOCK[^\n]*Olcbox::VpnWakeLock",power)
    assert_app_blocked()
    adb("shell","input","keyevent","224")
    adb("shell","input","keyevent","82")
    open_settings()
    control=card_node()
    assert control is not None and control.get("checked")=="false" and control.get("enabled")=="true"
    assert current_pref() is False and not service_active(),"OFF resurrected on UI relaunch"
    assert "YouTube startup:" not in logs(),"DPI startup observed on UI relaunch"
    print("OBHODUS_367_OFF_SCREEN_WIFI_LOSS_RESTORE_REOPEN PASS")
    crash=adb("logcat","-b","crash","-d",check=False).stdout.decode(errors="replace")
    assert PKG not in crash,"Application crash observed"
    print("OBHODUS_367_TOGGLE_ON_OFF_NATIVE_LIFECYCLE PASS cycles=4")
if __name__=="__main__":main()
