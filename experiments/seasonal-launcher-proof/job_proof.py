#!/usr/bin/env python3
"""Actual persisted one-shot JobScheduler alternative. No BootReceiver."""
from installed_proof import *
JOB="34710"
def job_state(tag):
    out=shell("cmd","jobscheduler","get-job-state","-u","0",PKG,JOB,check=False)
    dump=shell("dumpsys","jobscheduler")
    lines=dump.splitlines();matches=[]
    for i,line in enumerate(lines):
        if PKG in line and (JOB in line or "CutoffJob" in line):
            matches.extend(lines[max(0,i-1):min(len(lines),i+18)])
    result="\n".join(dict.fromkeys(matches))
    (OUT/(tag+"-jobs.txt")).write_text(out+"\n"+result)
    note("JOB_STATE",tag,repr(out),"PERSISTED" if "PERSISTED" in result.upper() else "no persisted marker")
    return out,result
def registered(out):
    low=out.lower()
    return bool(out) and not any(x in low for x in ("unknown","not found","no such","error","usage"))
def rows_identity(rows):
    return [(r[0],r[3:]) for r in app_rows(rows)]
def wait_rows(alias,name,expected=None):
    rows=[]
    for _ in range(10):
        rows=launcher_rows(name)
        apps=app_rows(rows)
        if apps and alias in (apps[0][2] or ""):break
        time.sleep(2)
    assert app_rows(rows) and alias in app_rows(rows)[0][2],rows
    if expected is not None:assert rows_identity(rows)==expected,(rows,expected)
    return rows
def home_tap():
    home();n=find("Seasonal Proof",8,True)
    if n is None:return False
    tap(n);return find("Seasonal Proof: isolated launcher test",15,True) is not None
if __name__=="__main__":
    note("ACTUAL_LAUNCHER",shell("cmd","package","resolve-activity","--brief","-a","android.intent.action.MAIN","-c","android.intent.category.HOME"))
    note("REAL_TIME_BEFORE",shell("date"))
    adb("root",check=False);adb("wait-for-device")
    adb("install","seasonal-proof-build/fixture.apk")
    shell("pm","grant",PKG,"android.permission.POST_NOTIFICATIONS",check=False)
    shell("appops","set",PKG,"ACTIVATE_VPN","allow",check=False)
    switch("2027-01-11")
    assert pin_ordinary()
    initial=wait_rows(".Normal","pin-normal")
    identity=rows_identity(initial)
    shot("job-home-normal")
    assert home_tap()
    vpn_ok=start_vpn()
    if not vpn_ok:
        out=shell("am","start-foreground-service","-n",PKG+"/.FixtureVpn",check=False)
        note("DIRECT_FIXTURE_VPN_START",out)
        for _ in range(12):
            if "TUN_OPEN=true" in state():vpn_ok=True;break
            time.sleep(1)
    note("JOB_TEST_TUN_AVAILABLE",vpn_ok,state())
    oldpid=pid()
    switch("2027-01-09")
    assert pid()==oldpid
    if vpn_ok:assert "TUN_OPEN=true" in state()
    home();wait_rows(".Holiday","pin-holiday",identity);shot("job-home-holiday")
    state_before,dump_before=job_state("future-cutoff")
    assert registered(state_before),(state_before,dump_before)
    note("PERSISTED_DUMP_MARKER","PERSISTED" in dump_before.upper())
    # Exercise genuine scheduler callback in ordinary execution. Inject only
    # local date into this fixture; 15s test latency is not production setting.
    shell("am","broadcast","-n",PKG+"/.Control","-a","proof.store","--es","date","2027-01-10")
    shell("am","broadcast","-n",PKG+"/.Control","-a","proof.schedule_short")
    auto=False
    for _ in range(45):
        if "ACTUAL_JOB_CALLBACK 2027-01-10" in latest("ACTUAL_JOB_CALLBACK"):
            auto=True;break
        time.sleep(2)
    note("AUTOMATIC_SHORT_JOB",auto)
    if not auto:
        out=shell("cmd","jobscheduler","run","-f","-u","0",PKG,JOB,check=False)
        note("MANUAL_JOB_TEST_TRIGGER",out);time.sleep(3)
    line=latest("ACTUAL_JOB_CALLBACK");assert "2027-01-10" in line,line
    line=latest("RECONCILE date=");assert "component="+PKG+".Normal" in line,line
    active=state();note("VPN_AFTER_JOB",active)
    assert pid()==oldpid and "receiver=2" in active
    if vpn_ok:assert "TUN_OPEN=true" in active
    wait_rows(".Normal","job-cutoff-normal",identity);shot("job-home-cutoff")
    after,_=job_state("after-cutoff")
    assert not registered(after),after
    assert home_tap()
    # Android force-stop cancels pending job. The next actual home tap must
    # open stable Main and do the cutoff without a second tap.
    switch("2027-01-09");home();wait_rows(".Holiday","before-force-stop",identity)
    shell("am","broadcast","-n",PKG+"/.Control","-a","proof.store","--es","date","2027-01-10")
    shell("am","force-stop",PKG)
    assert home_tap(),"First ordinary launch after missed job was not visible"
    assert "component="+PKG+".Normal" in latest("RECONCILE date=")
    assert "receiver=2" in state()
    home();wait_rows(".Normal","force-stop-fallback",identity)
    after,_=job_state("force-stop-fallback")
    assert not registered(after),after
    note("JOB_FORCE_STOP_FALLBACK PASS")
    # Persist a future one-shot before actual reboot, wait for real launcher
    # bookkeeping and job store flush. Only inspect system job state after
    # reboot BEFORE launching/opening the test package or manually triggering.
    switch("2027-01-09");home();wait_rows(".Holiday","before-reboot",identity)
    assert home_tap();home()
    state_before,dump_before=job_state("before-real-reboot")
    assert registered(state_before)
    time.sleep(30);shell("sync")
    (OUT/"before-reboot-log.txt").write_text(logs())
    adb("reboot",timeout=30);adb("wait-for-device",timeout=180)
    for _ in range(120):
        if shell("getprop","sys.boot_completed")=="1":break
        time.sleep(2)
    assert shell("getprop","sys.boot_completed")=="1"
    shell("input","keyevent","KEYCODE_WAKEUP");shell("input","keyevent","82");shell("wm","dismiss-keyguard",check=False)
    note("USER_AFTER_REBOOT",shell("am","get-started-user-state","0",check=False))
    time.sleep(5)
    after_reboot,dump_reboot=job_state("after-real-reboot-no-app-entry")
    persisted=registered(after_reboot) and "PERSISTED" in dump_reboot.upper()
    note("REAL_REBOOT_PERSISTED_JOB",persisted)
    # Read-only launcher DB proof. UI may still be locked/model not ready.
    adb("root",check=False);adb("wait-for-device")
    post=launcher_rows("after-real-reboot")
    pin_after=rows_identity(post)==identity and ".Holiday" in (app_rows(post)[0][2] if app_rows(post) else "")
    note("REAL_REBOOT_PIN_DB",pin_after)
    home();shot("real-reboot-home")
    note("RESULTS automatic_job_callback="+str(auto),"persisted_after_actual_reboot="+str(persisted),
         "pinned_row_after_reboot="+str(pin_after),"genuine_pin_switch_preserved=True","live_vpn_unchanged="+str(vpn_ok),"first_launch_fallback=True","job_canceled_and_service_disabled=True")
    note("REAL_TIME_AFTER",shell("date"))
    (OUT/"after-reboot-log.txt").write_text(logs())
