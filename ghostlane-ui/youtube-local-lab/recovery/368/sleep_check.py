"""Screen-off radio fixture for a disposable Android emulator, with UID firewall."""
import sys
import time
import re
from isolated import energy as e, fixture, adb, await_first_screen
import installed_screenshots_367 as ui

def asleep():
    return re.search(r'mWakefulness=Asleep\b',adb("shell","dumpsys","power").stdout.decode(errors="replace")) is not None

def radio_recovery():
    assert asleep(), "AVD not sleeping before recovery"
    e.assert_app_blocked()
    adb("shell","svc","data","disable")
    adb("shell","svc","wifi","enable")
    e.wait_for(lambda:"Wifi is enabled" in adb("shell","cmd","wifi","status").stdout.decode(), "Radio did not turn on",30)
    for attempt in range(3):
        if attempt==1:
            adb("shell","cmd","wifi","start-scan",check=False)
        elif attempt==2:
            # A sleeping AVD may suppress scans and auto-connect. Only request
            # the disposable AVD's already provisioned, open virtual network.
            assert adb("shell","getprop","ro.kernel.qemu").stdout.strip()==b"1"
            saved=adb("shell","cmd","wifi","list-networks").stdout.decode(errors="replace")
            if re.search(r'\bAndroidWifi\s+open\b',saved,re.I):
                adb("shell","cmd","wifi","connect-network","AndroidWifi","open",check=False)
            else:
                adb("shell","cmd","wifi","start-scan",check=False)
        for _ in range(20):
            if e.wifi_validated():
                assert asleep()
                print("ASLEEP_WIFI_VALIDATED",["automatic","scan","explicit_avd"][attempt])
                return
            time.sleep(1)
        assert not e.service_active() and e.current_pref() is False and not e.listeners()
        assert asleep()
        e.assert_app_blocked()
    raise AssertionError("OS did not revalidate Wi-Fi during sleep")

def run():
    e.offline()
    e.seed_held_without_service()
    e.open_settings()
    ui.tap("YouTube без рекламы")
    e.wait_for(lambda:e.current_pref() is False,"OFF not persisted")
    e.prepare_wifi()
    e.open_settings()
    assert e.current_pref() is False and not e.service_active() and not e.listeners()
    adb("logcat","-c")
    adb("shell","input","keyevent","3")
    adb("shell","input","keyevent","223")
    e.wait_for(asleep,"OS refused sleep")
    adb("shell","svc","wifi","disable")
    e.wait_for(lambda:not e.wifi_validated(),"Wi-Fi was not lost")
    time.sleep(20)
    assert e.current_pref() is False and not e.service_active() and not e.listeners()
    radio_recovery()
    time.sleep(30)
    assert asleep() and e.wifi_validated()
    assert not e.listeners() and not e.service_active() and e.current_pref() is False
    assert "YouTube startup:" not in e.logs()
    e.assert_app_blocked()
    adb("shell","input","keyevent","224")
    adb("shell","wm","dismiss-keyguard")
    e.open_settings()
    assert e.current_pref() is False and not e.service_active() and not e.listeners()
    assert e.card_node().get("checked")=="false"
    print("SLEEP_OFF_LOSS_RECONNECT_REOPEN PASS")

if __name__=="__main__":
    if sys.argv[1]=="network":
        await_first_screen()
        ui.send_link(ui.bundle())
        ui.tap(["Импортировать","Import"],wait=10)
        assert ui.find(fixture.START,wait=20) is not None
    elif sys.argv[1]=="exercise":
        run()
    else:
        raise ValueError(sys.argv[1])
