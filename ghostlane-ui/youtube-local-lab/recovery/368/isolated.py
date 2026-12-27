"""Companion to the API35 emulator job. Each scenario starts from a clean AVD."""
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ui-capture"))
import final_installed_audit_367 as fixture
import youtube_off_energy_367 as energy
from installed_screenshots_367 import PKG, nodes, adb, tap, launch, find

def await_first_screen():
    fixture.offline()
    launch()
    empty={"Вставить из буфера обмена","Paste from clipboard"}
    welcome={"Продолжить","Принять","Согласен","Continue","Accept"}
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        ns=nodes()
        labels={n.get(k) for n in ns if n.get("package")==PKG for k in ("text","content-desc")}
        if empty & labels:
            print("FRESH_EMPTY_APP PASS")
            return
        if welcome & labels:
            tap(sorted(welcome),optional=True,wait=1)
        time.sleep(1)
    # No clipboard, URL, network dump or raw UI text in workflow logs.
    print("FRESH_WINDOW", sorted({n.get("package","") for n in ns}), "app_nodes",len(labels))
    raise AssertionError("Expected onboarding or empty application")

def exercise():
    # Keep real cold OFF, listener, sleep, revalidation and restart assertions.
    # Run an additional live loss while the positive control has a listener.
    original=energy.background_cpu
    def with_live_loss(label,seconds=10):
        original(label,seconds)
        if label!="local_enabled_1":return
        active=energy.listeners()
        assert active and energy.current_pref() is True
        energy.assert_app_blocked()
        adb("shell","svc","wifi","disable")
        energy.wait_for(lambda:"Wifi is disabled" in adb("shell","cmd","wifi","status").stdout.decode(),
                        "Radio did not turn off",30)
        energy.wait_for(lambda:not (active & energy.listeners()),"Listener survived Wi-Fi loss",35)
        assert energy.current_pref() is True
        energy.assert_app_blocked()
        adb("logcat","-c")
        adb("shell","svc","wifi","enable")
        energy.wait_for(lambda:any("Transports: WIFI" in line and "VALIDATED" in line and
                         "NOT_VPN" in line for line in adb("shell","dumpsys","connectivity").stdout.decode(errors="replace").splitlines()),
                        "No revalidated Wi-Fi",90)
        energy.wait_for(lambda:"YouTube startup: local engine ready" in energy.logs() and
                        "route=youtube_local_only" in energy.logs() and bool(energy.listeners()-active),
                        "Missing fresh listener on recovery",45)
        energy.assert_app_blocked()
        print("LIVE_LOSS_NEW_LISTENER PASS")
    energy.background_cpu=with_live_loss
    energy.main()
    assert not energy.listeners(),"Unexpected listener after final OFF"

if __name__=="__main__":
    case=sys.argv[1]
    if case=="exercise":
        exercise()
    elif case=="consent":
        await_first_screen()
        fixture.external_http_consent()
    elif case=="network":
        await_first_screen()
        # Preflight belongs exclusively to the independent consent VM.
        # Use the same synthetic import, revoke/approve and repeated stops.
        fixture.external_http_consent=lambda:None
        fixture.main()
    else:
        raise ValueError(case)
