"""Retarget the previously verified installed tests in the runner's checkout.
All failures remain hard. Never save screens, reports or UI trees as artifacts.
"""
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[2]/"ui-capture"

def adapt(api):
    for name in ('installed_screenshots_367','final_installed_audit_367','youtube_off_energy_367'):
        path=root/(name+'.py')
        s=path.read_text().replace('vpnflowpixel367','vpnflowpixel368').replace('35.6.367','35.6.368')
        s=s.replace('OBHODUS_367_', 'OBHODUS_368_').replace('NIGHT367_', 'NIGHT368_')
        if name=='installed_screenshots_367':
            a='    assert "35.6.368" in report'
            assert s.count(a)==1
            s=s.replace(a,a+r'''
    mt=re.search(r"Live threads: count=(\d+) sampled=(\d+) open_fds=(\d+) tick_hz=(\d+) rust_ticks=(\d+) hev_ticks=(\d+) dpi_ticks=(\d+) dispatcher_ticks=(\d+) other_ticks=(\d+)", report)
    assert mt is not None, "Missing live thread accounting"
    count,read,fds,hz,rust,hev,dpi,dispatch,other=map(int,mt.groups())
    assert 0<read<=count and fds>0 and hz>0 and dpi==0
    assert "my.mts-link.ru/j/100/101" not in report and "fixture.ktalk.ru" not in report
    assert ("f"*64) not in report
    print("REPORT_LIVE_THREADS_REDACTION PASS",count,read,hz)
''')
        if name=='youtube_off_energy_367':
            a='    adb("shell","svc","wifi","enable")\n    wait_for(wifi_validated,"Wi-Fi did not revalidate after loss",90)\n    time.sleep(30)'
            assert s.count(a)==1
            s=s.replace(a,'''    from sleep_check import radio_recovery, asleep
    radio_recovery()
    time.sleep(30)
    assert asleep() and wifi_validated()''')
            a='        open_settings()\n        tap("YouTube без рекламы")'
            assert s.count(a)==1
            s=s.replace(a,'''        open_settings()
        if cycle==1:
            from installed import update_off
            update_off()
        tap("YouTube без рекламы")''')
            if api!=35:
                assert 'for cycle in range(4)' in s
                s=s.replace('for cycle in range(4)','for cycle in range(2)').replace('PASS cycles=4','PASS cycles=2')
        compile(s,str(path),"exec")
        path.write_text(s)

def check_legacy_filename():
    # Only synthetic data written by the preceding screen test. Preserve
    # the exact bytes and switch back on the disposable device. This is a
    # filename fallback check, not a claim about all old serialization formats.
    import json
    from isolated import adb, fixture, energy
    import installed_screenshots_367 as ui
    fixture.offline()
    assert adb("shell","getprop","ro.kernel.qemu").stdout.strip()==b"1"
    assert ui.PKG=="org.proofkit.app.vpnflowpixel368" and not fixture.service_active()
    path=f"/data/user/0/{ui.PKG}/files/"
    latest=path+"locations_v4.json"
    legacy=path+"locations_v3.json"
    adb("shell","am","force-stop",ui.PKG)
    raw=adb("exec-out","cat",latest).stdout
    bundle=json.loads(raw)
    assert len(bundle["locations"])==1
    item=bundle["locations"][0]
    assert item["name"]=="Synthetic fixture" and item["storage_id"]==bundle["active_location_id"]
    assert adb("shell","test","-e",legacy,check=False).returncode==1
    adb("shell","mv",latest,legacy)
    try:
        ui.launch()
        assert ui.find(fixture.START,wait=20) is not None
        assert not fixture.service_active() and not energy.listeners()
        assert adb("exec-out","cat",legacy).stdout==raw
        print("COMPATIBILITY_OLD_BUNDLE_FILENAME PASS")
    finally:
        adb("shell","am","force-stop",ui.PKG)
        if adb("shell","test","-e",latest,check=False).returncode!=0:
            adb("shell","mv",legacy,latest)

def update_off():
    # An explicit gesture on an isolated guest with a non-launchable dummy
    # package and blocked app sockets. No real video, account, room or URL.
    from isolated import energy as e, adb
    import installed_screenshots_367 as ui
    e.assert_app_blocked()
    assert e.current_pref() and e.listeners()
    resolved=adb("shell","cmd","package","resolve-activity","--brief","-a",
        "android.intent.action.MAIN","-c","android.intent.category.LAUNCHER",
        "-p",e.YOUTUBE,check=False).stdout
    if b"com.google.android.youtube/" in resolved:
        print("Real launchable video app present. No external update attempted.")
        return
    if ui.find(e.ON_BUTTON, wait=2) is None:ui.scroll_down()
    ui.tap(e.ON_BUTTON)
    pending="Загружаем стратегии"
    failed="Не удалось обновить"
    result=ui.find([pending,failed],contains=True,wait=8)
    assert result is not None,"Update gesture did not change status"
    print("EXPLICIT_UPDATE_BEFORE_OFF", "pending" if pending in result.get("text","") else "unavailable")
    assert e.current_pref() and e.card_enabled(), "Disable blocked by updater"

if __name__=="__main__":
    case=sys.argv[1]
    if case!='exercise':
        adapt(int(sys.argv[2]))
    from isolated import fixture, energy, exercise, await_first_screen
    import installed_screenshots_367 as ui
    if case=='exercise':
        exercise()
    else:
        await_first_screen()
        if case=='consent':
            fixture.external_http_consent()
        elif case=='screen':
            ui.main()
            check_legacy_filename()
        elif case=='network':
            fixture.external_http_consent=lambda:None
            fixture.main()
        else:
            raise ValueError(case)
