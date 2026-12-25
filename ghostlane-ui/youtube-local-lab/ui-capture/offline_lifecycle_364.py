#!/usr/bin/env python3
"""Exercise real APK start/cancel/reopen using only a disconnected emulator."""
import re,shlex,time,sys
from installed_screenshots_364 import adb,nodes,find,center,tap,launch,bundle,settings,back,PKG
START=["Разблокировать","Повторить","Connect","Retry"]
STOP=["Отмена","Отключить","Cancel","Disconnect"]
def service_active():
    raw=adb("shell","dumpsys","activity","services",PKG).stdout.decode(errors="replace")
    return bool(re.search(r"ServiceRecord[^\n]*OlcboxVpnService",raw))
def offline():
    assert adb("shell","settings","get","global","airplane_mode_on").stdout.strip()==b"1"
    assert adb("shell","settings","get","global","wifi_on").stdout.strip()==b"0"
    assert adb("shell","settings","get","global","mobile_data").stdout.strip()==b"0"
def wait_inactive():
    for _ in range(30):
        if not service_active() and find(START,wait=1) is not None:return
        time.sleep(1)
    raise AssertionError("VPN service or busy UI remained after cancellation")
def permission(positive):
    accepted={"OK","ОК","Ok","Allow","Разрешить"} if positive else {"Cancel","Отмена","Не разрешать"}
    for _ in range(12):
        for n in nodes():
            if n.get("package") in ("com.android.vpndialogs","com.android.settings") and n.get("text") in accepted:
                x,y=center(n);adb("shell","input","tap",str(x),str(y));return True
        time.sleep(.5)
    return False
def active():
    for _ in range(20):
        if service_active():return True
        time.sleep(.5)
    return False
def main():
    offline();launch()
    for _ in range(2):tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
    r=adb("shell","am","start","-W","-a","android.intent.action.VIEW","-d",shlex.quote(bundle()),"-p",PKG)
    assert b"Error:" not in r.stdout
    time.sleep(2);tap(["Импортировать","Import"],optional=True,wait=2)
    assert find(START,wait=20) is not None
    tap(START)
    tap(["Понятно","Got it"],optional=True,wait=3)
    assert permission(False),"First VPN permission dialog not observed"
    wait_inactive();print("NIGHT364_OFFLINE_PERMISSION_DENIAL PASS")
    tap(START);tap(["Понятно","Got it"],optional=True,wait=2)
    assert permission(True),"Second VPN permission dialog not observed"
    assert active(),"Actual VPN service did not start after accepted permission"
    if find(STOP,wait=5) is None:raise AssertionError("No cancel action while offline start pending")
    tap(STOP);wait_inactive();print("NIGHT364_OFFLINE_START_CANCEL PASS")
    # Repeat actual start/cancel with permission already granted.
    for i in range(3):
        offline();tap(START)
        assert active(),f"Service not observed on cycle {i}"
        tap(STOP,wait=8)
        wait_inactive()
    print("NIGHT364_OFFLINE_REPEATED_START_CANCEL PASS cycles=3")
    # Background and relaunch after final stop must not recreate VPN.
    adb("shell","input","keyevent","3");time.sleep(3)
    assert not service_active()
    launch();wait_inactive()
    adb("shell","am","force-stop",PKG);launch();wait_inactive()
    offline()
    for i in range(3):
        time.sleep(4);assert not service_active(),"Unexpected reconnect after final stop"
    crash=adb("logcat","-b","crash","-d",check=False).stdout.decode(errors="replace")
    assert PKG not in crash,"Application crash observed"
    print("NIGHT364_OFFLINE_REOPEN_NO_GHOST_SERVICE PASS")
if __name__=="__main__":main()
