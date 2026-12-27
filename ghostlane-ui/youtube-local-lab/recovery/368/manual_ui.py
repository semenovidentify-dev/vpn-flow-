"""Manual gesture and OFF on a fresh isolated AVD with a launchable YouTube.

Both app UIDs have IPv4+IPv6 non-loopback traffic dropped. Never interact
with a video, real room or account. Nothing from the UI or network is saved.
"""
import sys,time
from installed import adapt

def main():
    first = sys.argv[1] == "setup"
    if first:
        adapt(int(sys.argv[2]))
    from isolated import adb, fixture, energy as e, await_first_screen
    import installed_screenshots_367 as ui
    if first:
        await_first_screen()
        ui.send_link(ui.bundle())
        ui.tap(["Импортировать","Import"])
        assert ui.find(fixture.START,wait=20) is not None
        return
    assert sys.argv[1]=="run"
    e.offline()
    e.seed_held_without_service()
    e.open_settings()
    ui.tap("YouTube без рекламы")
    e.wait_for(lambda:e.current_pref() is False,"No cold OFF")
    assert not e.service_active()
    e.prepare_wifi()
    e.open_settings()
    e.enable_from_settings()
    e.wait_for(lambda:e.service_active() and "YouTube startup: local engine ready" in e.logs() and
               "route=youtube_local_only" in e.logs() and bool(e.listeners()),"No ready control")
    e.assert_app_blocked()
    uid=e.app_uid(ui.PKG)
    def pending():
        for fn in ('tcp','tcp6'):
            rows=adb("exec-out","cat","/proc/net/"+fn).stdout.splitlines()[1:]
            for line in rows:
                cells=line.split()
                if len(cells)>7 and cells[7]==str(uid).encode() and cells[3]==b"02" and cells[2].endswith(b":01BB"):
                    return True
        return False

    e.open_settings()
    if ui.find(e.ON_BUTTON,wait=1) is None:ui.scroll_down()
    ctrl=ui.find(e.ON_BUTTON,wait=6)
    assert ctrl is not None and not pending()
    x,y=ui.center(ctrl)
    orig=e.listeners()
    assert orig
    e.assert_app_blocked()
    adb("logcat","-c")
    adb("shell","input","tap",str(x),str(y))
    # A launcher transition is independent evidence of update admission.
    launched=False
    seen_pending=False
    end=time.monotonic()+3
    while time.monotonic()<end:
        raw=adb("shell","dumpsys","activity","activities").stdout.splitlines()
        launched=any(b"ResumedActivity" in row and e.YOUTUBE.encode() in row for row in raw)
        seen_pending=seen_pending or pending()
        if launched:break
        time.sleep(.1)
    if launched:
        adb("shell","am","force-stop",e.YOUTUBE)
    ns=ui.nodes()
    if not any(n.get("package")==ui.PKG and n.get("text")=="YouTube без рекламы" for n in ns):
        e.open_settings()
        ns=ui.nodes()
    labels={n.get('text','') for n in ns if n.get('package')==ui.PKG}
    busy=any("Загружаем стратегии" in t for t in labels)
    failed=any("Не удалось обновить" in t for t in labels)
    assert launched or busy or failed or seen_pending,"No admission observed"
    switch=next(n for n in ns if n.get('package')==ui.PKG and n.get('text')=="YouTube без рекламы")
    x,y=ui.center(switch)
    at_off=pending()
    adb("shell","input","tap",str(x),str(y))
    print("UPDATE_ADMISSION", "launcher",launched,"fetching_ui",busy,
          "retained",failed,"https_pending",seen_pending,"pending_at_disable",at_off)
    e.wait_for(lambda:e.current_pref() is False,"OFF blocked during update")
    e.wait_for(lambda:"YouTube local engine stopped after preference off" in e.logs(),
               "Native stop not observed",35)
    e.wait_for(lambda:not e.service_active() and not pending() and not e.listeners(),
               "Residual service, listener or update",35)
    e.assert_app_blocked()
    assert ui.find(e.ON_BUTTON,wait=1) is None
    assert e.card_node().get("checked")=="false"
    time.sleep(32)
    assert not e.service_active() and not pending() and not e.listeners() and e.current_pref() is False
    assert "YouTube startup:" not in e.logs().split("YouTube local engine stopped after preference off")[-1]
    assert ui.PKG not in adb("logcat","-b","crash","-d",check=False).stdout.decode(errors="replace")
    print("UPDATE_OFF_DWELL_32 PASS")

if __name__=="__main__":
    main()
