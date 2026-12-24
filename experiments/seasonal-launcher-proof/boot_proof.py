#!/usr/bin/env python3
"""Narrow actual reboot proof; prior run proved ordinary pin + live TUN + fallback."""
from installed_proof import *
def receiver_state(tag):
    dump=shell("dumpsys","package",PKG,check=False)
    lines=[x for x in dump.splitlines() if any(y in x for y in ("Cutoff","BOOT_COMPLETED","stopped=","enabledComponents","disabledComponents"))]
    note("RECEIVER_STATE",tag,"\n".join(lines))
    (OUT/(tag+"-receiver.txt")).write_text("\n".join(lines))
    note("USER_UNLOCKED",tag,shell("cmd","user","is-user-unlocked","0",check=False))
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
    receiver_state("before-reboot")
    alarm_dump("before-reboot")
    (OUT/"before-reboot-log.txt").write_text(logs())
    adb("reboot",timeout=30)
    adb("wait-for-device",timeout=180)
    for _ in range(120):
        if shell("getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    assert shell("getprop","sys.boot_completed")=="1"
    shell("input","keyevent","82");shell("wm","dismiss-keyguard",check=False)
    # Wait until user/launcher are actually available, not only boot property.
    for _ in range(35):
        note("BOOT_USER",shell("cmd","user","is-user-unlocked","0",check=False))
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
        out=shell("am","broadcast","-a","android.intent.action.BOOT_COMPLETED","-p",PKG,check=False)
        note("INJECTED_BOOT_BROADCAST",out);time.sleep(3)
        line=latest("BOOT_SCHEDULE");note("INJECTED_BOOT_CALLBACK",line)
    else:
        adb("root",check=False);adb("wait-for-device",timeout=60)
    before_cutoff=app_rows(launcher_rows("post-reboot-holiday"))
    assert [(r[0],r[3:]) for r in before_cutoff]==[(r[0],r[3:]) for r in initial],(initial,before_cutoff)
    home();icon=find("Seasonal Proof",8,True);assert icon;tap(icon)
    assert find("Seasonal Proof: isolated launcher test",15,True) is not None
    home();switch("2027-01-10","proof.alarm")
    assert "receiver=2" in state()
    final=app_rows(launcher_rows("post-reboot-cutoff"))
    assert [(r[0],r[3:]) for r in final]==[(r[0],r[3:]) for r in initial],(initial,final)
    assert ".Normal" in final[0][2]
    alarm_dump("after-final-cutoff")
    shot("boot-proof-final-home")
    note("BOOT_PROOF_RESULT actual_boot_callback="+str(actual),"pin_preserved=True","cutoff_receiver_disabled=True")
