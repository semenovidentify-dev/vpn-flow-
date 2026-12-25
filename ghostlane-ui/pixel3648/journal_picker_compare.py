import time
import re
import shlex
from installed_ui_regression import *

def observe(stage):
    ns = nodes()
    print(stage, [(n.get("text"), n.get("content-desc"), n.get("package"), n.get("resource-id"), n.get("clickable"), n.get("bounds")) for n in ns])
    (OUTPUT/f"{stage}.png").write_bytes(adb("exec-out", "screencap","-p").stdout)
    report = adb("logcat","-d", "-t", "1500",check=False).stdout.decode(errors="replace")
    filtered = "\n".join(line for line in report.splitlines() if any(t in line.lower() for t in ("createdocument","create_document","documentsui","activitytaskmanager", "activitynotfound", "androidruntime", "obhodusfixture")))
    print("DIAGNOSTIC", stage, filtered[-28000:])
    (OUTPUT/f"{stage}.log").write_text(filtered)
    return ns

def launch_picker(stage, save=False):
    ensure(["Журнал ошибок","Сохранить"], True)
    resolution = adb("shell","cmd","package","resolve-activity","--brief","-a","android.intent.action.CREATE_DOCUMENT","-c","android.intent.category.OPENABLE","-t","text/plain",check=False)
    print("CREATE_DOCUMENT_RESOLVER",resolution.stdout.decode(), resolution.stderr.decode())
    ns = observe(stage+"-before")
    clickable = [n for n in ns if n.get("package")==PKG and n.get("clickable")=="true" and any(c.get("text")=="Сохранить" for c in n.iter())]
    assert clickable, "save text lacks clickable ancestor"
    bounds = min((list(map(int,re.findall(r"\d+", n.get("bounds","")))) for n in clickable),key=lambda q:(q[2]-q[0])*(q[3]-q[1]))
    print("SAVE_CLICK", bounds)
    before = set(adb("shell","find","/sdcard/Download","/sdcard/Documents","-type","f",check=False).stdout.decode().splitlines())
    adb("logcat","-c",check=False)
    adb("shell","input","tap",str((bounds[0]+bounds[2])//2),str((bounds[1]+bounds[3])//2))
    deadline=time.monotonic()+35
    provider=None
    while time.monotonic()<deadline:
        ns=nodes()
        if any("documentsui" in n.get("package","").lower() for n in ns):
            provider=ns
            break
        time.sleep(1)
    observe(stage+"-after")
    if provider is None:
        print("PICKER_MISSING", stage)
        return False
    print("PICKER_VISIBLE",stage)
    if not save:
        adb("shell","input","keyevent","4")
        ensure(["Сохранить"],True)
        return True
    candidates = [n for n in provider if "documentsui" in n.get("package","").lower() and n.get("clickable")=="true" and ("save" in n.get("resource-id","").lower() or n.get("text","").casefold() in ("save","сохранить"))]
    assert candidates, "visible picker lacks save button"
    bounds=list(map(int,re.findall(r"\d+",candidates[0].get("bounds",""))))
    adb("shell","input","tap",str((bounds[0]+bounds[2])//2),str((bounds[1]+bounds[3])//2))
    time.sleep(4)
    after=set(adb("shell","find","/sdcard/Download","/sdcard/Documents","-type","f",check=False).stdout.decode().splitlines())
    new=[p for p in (after-before) if p.startswith("/sdcard/") and p.endswith(".txt")]
    verified=any(b"Entries:" in adb("shell","cat",shlex.quote(p),check=False).stdout for p in new)
    print("FILE_REPORT_VERIFIED",verified,new)
    print("PICKER_SAVE_OUTCOME",stage)
    observe(stage+"-saved")
    return verified

launch_app()
for _ in range(2):
    tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
import_bundle(bundle("f","101","LTE-Permanent"))
open_settings()
tap("Журнал ошибок",contains=True)
first=launch_picker("fresh",False)
# Independently test clipboard then save; re-enter journal if fresh launch did not return.
ensure(["Журнал ошибок","Скопировать","Сохранить"],True)
clipboard_fixture()
tap("Скопировать")
time.sleep(1)
adb("shell","am","start","-W","-n","test.obhodus.clip348/.Fixture","--ez","read","true")
time.sleep(3)
assert b"REPORT_COPY_OK=true" in adb("logcat","-d","-s","ObhodusFixture:I","*:S").stdout
second=launch_picker("after-clipboard",True)
print("JOURNAL_RESULT",PKG,"fresh",first,"after_clipboard",second)
assert first and second,"journal save regression"
