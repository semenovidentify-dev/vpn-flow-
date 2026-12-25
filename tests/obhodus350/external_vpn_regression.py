#!/usr/bin/env python3
"""Actual installed 350 Wi-Fi handoff test. Synthetic key, no external traffic."""
import installed_ui_regression as ui
import time,subprocess as sp
from pathlib import Path
PKG=ui.PKG
EXT="test.obhodus.external348"
OUT=Path("external-proof-artifacts");OUT.mkdir(exist_ok=True)
def shell(*args):return ui.adb("shell",*args,check=False).stdout.decode(errors="replace").strip()
def logs():return ui.adb("logcat","-d","-s","External348:I","*:S",check=False).stdout.decode(errors="replace")
def latest(prefix):
    lines=[x for x in logs().splitlines() if prefix in x]
    return lines[-1] if lines else ""
def note(*args):print(*args,flush=True)
def shot(name): (OUT/(name+".png")).write_bytes(ui.adb("exec-out","screencap","-p").stdout)
def status_snapshot(name):
    dump=shell("dumpsys","vpn_management")
    # Keep only fixture/production package and VPN state lines; all app data is
    # synthetic and no user credentials or external endpoint is present.
    relevant=[x for x in dump.splitlines() if EXT in x or PKG in x or "mPackage" in x or "mInterface" in x]
    (OUT/(name+".txt")).write_text("\n".join(relevant))
    note("VPN_STATE",name,relevant)
    return "\n".join(relevant)
def fixture(start=False):
    args=["am","start","-W","-n",EXT+"/.Fixture"]
    if start:args+=["--ez","start","true"]
    shell(*args);time.sleep(2)
def checked_lte():
    ns=ui.nodes()
    labels=[n for n in ns if n.get("package")==PKG and "Только на LTE" in (n.get("text","")+" "+n.get("content-desc",""))]
    for n in ns:
        if n.get("package")==PKG and n.get("checkable")=="true" and n.get("checked")=="true":
            texts=[x.get("text","")+" "+x.get("content-desc","") for x in n.iter()]
            if any("Только на LTE" in x for x in texts):return True
            # Compose can expose the text and switch as siblings. Require the
            # checked switch to occupy the actual Only-LTE row, not any switch.
            if n.get("class","").endswith("Switch") and any(abs(ui.center_y(n)-ui.center_y(label)) <= 80 for label in labels):
                return True
    return False
def notifications():
    dump=shell("dumpsys","notification","--noredact")
    return [x for x in dump.splitlines() if "Wi-Fi · VPN выключен" in x or "Другой VPN активен" in x or "Обходус · Автоподключение" in x]
if __name__=="__main__":
    try:
        # Disposable emulator only: use actual validated Wi-Fi, no mobile path.
        ui.adb("root",check=False,timeout=30);ui.adb("wait-for-device",timeout=60)
        shell("svc","wifi","enable");shell("svc","data","disable")
        ui.adb("install","candidate/VPNFlow-theme-arm64.apk")
        ui.adb("install","external-vpn-fixture/fixture.apk")
        shell("pm","grant",PKG,"android.permission.POST_NOTIFICATIONS")
        shell("pm","grant",EXT,"android.permission.POST_NOTIFICATIONS")
        shell("cmd","locale","set-app-locales",PKG,"--user","0","--locales","ru-RU")
        fixture()
        validated=False
        for _ in range(10):
            if "PHYSICAL_WIFI_VALIDATED=true" in latest("PHYSICAL_WIFI_VALIDATED"):
                validated=True;break
            time.sleep(2);fixture()
        note("ACTUAL_WIFI",latest("PHYSICAL_WIFI_VALIDATED"))
        if not validated:
            note("OBHODUS_350_EXTERNAL_WIFI_ENVIRONMENT_LIMITATION no validated physical Wi-Fi")
            raise SystemExit(2)
        # Consent only for this disposable emulator. Do not start a live VPN
        # transport or contact a room. Arm the actual Only-LTE switch on Wi-Fi.
        shell("appops","set",PKG,"ACTIVATE_VPN","allow")
        ui.launch_app()
        for _ in range(2):
            ui.tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
        ui.import_bundle(ui.bundle("f","101","Synthetic external test"))
        ui.open_settings()
        ui.tap("Только на LTE",contains=True)
        for _ in range(8):
            if checked_lte():break
            time.sleep(1)
        if not checked_lte():
            note("OBHODUS_350_EXTERNAL_WIFI_ENVIRONMENT_LIMITATION appops consent could not arm actual setting")
            shot("lte-arm-environment")
            raise SystemExit(2)
        time.sleep(2)
        note("ARMED_WIFI_NOTIFICATIONS",notifications())
        before=status_snapshot("before-external")
        # A prepared package can legitimately be listed even with no live TUN;
        # the external fixture establishment below is the actual handoff check.
        shell("appops","set",EXT,"ACTIVATE_VPN","allow")
        fixture(start=True)
        # Explicit fixture user consent if appops preauthorization is unavailable.
        for _ in range(12):
            if "FIXTURE_ESTABLISHED=true" in latest("FIXTURE_ESTABLISHED"):break
            n=ui.find(["OK","Allow","Connect"],False,2,pkg="com.android.vpndialogs")
            if n is not None:ui.tap(["OK","Allow","Connect"],pkg="com.android.vpndialogs")
            time.sleep(1)
        if "FIXTURE_ESTABLISHED=true" not in latest("FIXTURE_ESTABLISHED"):
            # Root in disposable emulator can start the pre-authorized no-route
            # test service directly; if unavailable report fixture limitation.
            note("DIRECT_FIXTURE_START",shell("am","start-foreground-service","-n",EXT+"/.ExternalVpn"))
            for _ in range(8):
                if "FIXTURE_ESTABLISHED=true" in latest("FIXTURE_ESTABLISHED"):break
                time.sleep(1)
        if "FIXTURE_ESTABLISHED=true" not in latest("FIXTURE_ESTABLISHED"):
            note("OBHODUS_350_EXTERNAL_WIFI_ENVIRONMENT_LIMITATION no-route external fixture consent/start failed")
            shot("external-fixture-environment")
            raise SystemExit(2)
        first=status_snapshot("external-established")
        note("EXTERNAL_ESTABLISHED",latest("FIXTURE_ESTABLISHED"))
        assert EXT in first, "External actual OS VPN owner not observed"
        ui.launch_app()
        if ui.find(["Только на LTE"], True, 3) is None:ui.open_settings()
        time.sleep(4)
        assert checked_lte(),"Only-LTE user mode unexpectedly disarmed while external VPN is on Wi-Fi"
        shot("only-lte-external-active")
        after=status_snapshot("after-obhodus-settings")
        # Opening Obhodus and observing network callbacks must not obtain
        # VpnService.prepare or revoke the fixture. The explicit test read does
        # not call prepare, it simply logs the actual TUN fd's validity.
        fixture()
        assert "FIXTURE_TUN_OPEN=true" in latest("FIXTURE_TUN_OPEN"),latest("FIXTURE_TUN_OPEN")
        assert "FIXTURE_REVOKED" not in logs(), logs()
        assert EXT in after,(first,after)
        (OUT/"external-fixture-log.txt").write_text(logs())
        note("OBHODUS_350_EXTERNAL_VPN_ON_WIFI_PASS actual TUN not revoked after Obhodus settings, Only LTE armed")
    finally:
        shell("am","force-stop",EXT)
        shell("am","force-stop",PKG)
        shell("svc","data","enable")
