#!/usr/bin/env python3
"""Narrow actual reboot proof; prior run proved ordinary pin + live TUN + fallback."""
from installed_proof import *
def receiver_state(tag):
    dump=shell("dumpsys","package",PKG,check=False)
    lines=[x for x in dump.splitlines() if any(y in x for y in ("Cutoff","BOOT_COMPLETED","stopped=","enabledComponents","disabledComponents"))]
    note("RECEIVER_STATE",tag,"\n".join(lines))
    (OUT/(tag+"-receiver.txt")).write_text("\n".join(lines))
    note("USER_UNLOCKED",tag,shell("am","get-started-user-state","0",check=False))
    note("APP_STANDBY",tag,shell("am","get-standby-bucket",PKG,check=False))
if __name__=="__main__":
    note("ACTUAL_LAUNCHER",shell("cmd","package","resolve-activity","--brief","-a","android.intent.action.MAIN","-c","android.intent.category.HOME"))
    adb("root",check=False);adb("wait-for-device")
    adb("install","seasonal-proof-build/fixture.apk")
    switch("2027-01-11")
    assert pin_ordinary()
    initial=app_rows(launcher_rows("boot-proof-pin"))
    assert initial
    start_activity("Normal")
    switch("2027-01-09")
    home()
    # Wait for the real launcher row to become Holiday before reboot; otherwise
    # an artificial immediate reboot races its asynchronous bookkeeping.
    for _ in range(12):
        rows=app_rows(launcher_rows("pre-reboot-holiday"))
        if rows and ".Holiday" in rows[0][2]:break
        time.sleep(2)
    assert rows and ".Holiday" in rows[0][2],rows
    icon=find("Seasonal Proof",8,True);assert icon;tap(icon)
    assert find("Seasonal Proof: isolated launcher test",15,True)
    home();shot("boot-before-home")
    time.sleep(30)
    shell("sync")
    receiver_state("before-reboot")
    alarm_dump("before-reboot")
    (OUT/"before-reboot-log.txt").write_text(logs())
    adb("reboot",timeout=30)
    adb("wait-for-device",timeout=180)
    for _ in range(120):
        if shell("getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    assert shell("getprop","sys.boot_completed")=="1"
    shell("input","keyevent","KEYCODE_WAKEUP");shell("input","keyevent","82");note("DISMISS_KEYGUARD",shell("wm","dismiss-keyguard",check=False))
    time.sleep(3);shot("boot-initial-screen")
    unlock=shell("am","get-started-user-state","0",check=False);note("BOOT_INITIAL_USER",unlock)
    if "UNLOCKED" not in unlock:
        shell("input","swipe","540","2100","540","550","600");time.sleep(3)
        note("BOOT_AFTER_SWIPE",shell("am","get-started-user-state","0",check=False));shot("boot-after-swipe")
    home();shot("boot-home-screen")
    # Wait until user/launcher are actually available, not only boot property.
    for _ in range(40):
        note("BOOT_USER",shell("am","get-started-user-state","0",check=False))
        line=latest("BOOT_SCHEDULE")
        if line:break
        time.sleep(2)
    boot_line=latest("BOOT_SCHEDULE");note("ACTUAL_BOOT_CALLBACK",boot_line)
    receiver_state("after-reboot")
    alarm_dump("after-reboot")
    # Keep the existing app row and do not touch emulator clock. Confirm that
    # a real boot re-arms, or separately exercise Android's official injected
    # BOOT_COMPLETED command and report the boundary.
    actual=bool(boot_line)
    if not actual:
        note("BOOT_CALLBACK_NOT_OBSERVED")
        # Android developer docs recommend this command to test receiver behavior.
        adb("root",check=False);adb("wait-for-device",timeout=60)
        out=shell("am","broadcast","-a","android.intent.action.BOOT_COMPLETED","-n",PKG+"/.Cutoff","--include-stopped-packages",check=False)
        note("INJECTED_BOOT_BROADCAST",out);time.sleep(3)
        line=latest("BOOT_SCHEDULE");note("INJECTED_BOOT_CALLBACK",line)
    else:
        adb("root",check=False);adb("wait-for-device",timeout=60)
    note("POST_REBOOT_QUERY",shell("cmd","package","resolve-activity","--brief","-a","android.intent.action.MAIN","-c","android.intent.category.LAUNCHER","-p",PKG,check=False))
    before_cutoff=app_rows(launcher_rows("post-reboot-holiday"))
    assert [(r[0],r[3:]) for r in before_cutoff]==[(r[0],r[3:]) for r in initial],(initial,before_cutoff)
    home();icon=find("Seasonal Proof",8,True)
    if icon is None:shot("boot-home-missing");note("HOME_NODES",[(n.get("text"),n.get("content-desc"),n.get("package")) for n in nodes()]);assert icon,"Actual pinned home icon not visible after reboot"
    tap(icon)
    assert find("Seasonal Proof: isolated launcher test",15,True) is not None
    home();switch("2027-01-10","proof.alarm")
    assert "receiver=2" in state()
    final=app_rows(launcher_rows("post-reboot-cutoff"))
    assert [(r[0],r[3:]) for r in final]==[(r[0],r[3:]) for r in initial],(initial,final)
    assert ".Normal" in final[0][2]
    alarm_dump("after-final-cutoff")
    shot("boot-proof-final-home")
    note("BOOT_PROOF_RESULT actual_boot_callback="+str(actual),"pin_preserved=True","cutoff_receiver_disabled=True")
