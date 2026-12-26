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
    # Android can report wifi_on=3 (disabled specifically by airplane mode).
    # Read actual Wi-Fi state and absence of a default network as well; never
    # run the synthetic start if either radio or network state is ambiguous.
    for _ in range(20):
        airplane=adb("shell","settings","get","global","airplane_mode_on").stdout.decode().strip()
        wifi=adb("shell","cmd","wifi","status").stdout.decode(errors="replace").strip()
        wifi_setting=adb("shell","settings","get","global","wifi_on").stdout.decode().strip()
        mobile=adb("shell","settings","get","global","mobile_data").stdout.decode().strip()
        net=adb("shell","dumpsys","connectivity").stdout.decode(errors="replace")
        default=re.search(r"Active default network:\s*([^\r\n]+)",net)
        default=default.group(1).strip() if default else "unknown"
        print(f"OFFLINE_STATE airplane={airplane} wifi_setting={wifi_setting} wifi={wifi.splitlines()[:1]} mobile={mobile} default={default}")
        # Android's mobile_data value is the stored user preference, not the
        # actual radio state when airplane mode is enabled. Require both the
        # observed disconnected network AND the enforced IPv4/IPv6 egress block.
        fw4=adb("shell","iptables","-C","OUTPUT","!","-o","lo","-j","DROP",check=False)
        fw6=adb("shell","ip6tables","-C","OUTPUT","!","-o","lo","-j","DROP",check=False)
        if (airplane=="1" and "wifi is disabled" in wifi.lower()
                and wifi_setting in ("0","3")
                and default.lower() in ("none","null","-1")
                and fw4.returncode==0 and fw6.returncode==0):
            return
        time.sleep(1)
    raise AssertionError("Offline radio/network state not established; no VPN start attempted")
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
def stop_pending_or_failed():
    # A cold start without network is allowed to fail immediately with Retry
    # rather than linger in Connecting. In that case the existing foreground
    # notification deliberately retains a Stop action. Exercise its exact
    # action against the actual nonexported service as rooted test harness.
    if find(STOP,wait=2) is not None:
        tap(STOP,wait=2)
        print("NIGHT364_OFFLINE_PENDING_UI_CANCEL_OBSERVED")
    else:
        assert find(START,wait=8) is not None,"Neither cancel nor terminal retry rendered"
        if service_active():
            result=adb("shell","am","startservice","-n",f"{PKG}/org.olcbox.app.vpn.service.OlcboxVpnService",
                       "-a","org.olcbox.app.vpn.service.OlcboxVpnService.STOP",check=False)
            assert result.returncode==0 and b"Error" not in result.stdout and b"Error" not in result.stderr,"Notification Stop action could not be dispatched"
        print("NIGHT364_OFFLINE_COLD_FAILURE_STOP_ACTION")
    wait_inactive()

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
    stop_pending_or_failed();print("NIGHT364_OFFLINE_START_TERMINATE PASS")
    # Repeat actual start/cancel with permission already granted.
    for i in range(3):
        offline();tap(START)
        assert active(),f"Service not observed on cycle {i}"
        stop_pending_or_failed()
    print("NIGHT364_OFFLINE_REPEATED_START_TERMINATE PASS cycles=3")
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
