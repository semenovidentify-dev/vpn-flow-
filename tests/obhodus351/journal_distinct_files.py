import time
import re
import shlex
import sys
from pathlib import Path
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
    # Use distinct explicit document names; never delete app-owned output
    # via adb shell. That cleanup was denied after the first real 550-byte save.
    expected_name = "obhodus-report.txt" if stage=="fresh" else "obhodus-report-after-clipboard.txt"
    if stage!="fresh":
        fields=[n for n in provider if "documentsui" in n.get("package","").lower() and n.get("resource-id")=="android:id/title" and n.get("class")=="android.widget.EditText"]
        assert len(fields)==1, "Cannot find unique filename edit box"
        q=list(map(int,re.findall(r"\d+",fields[0].get("bounds",""))))
        old_name=fields[0].get("text","")
        adb("shell","input","tap",str((q[0]+q[2])//2),str((q[1]+q[3])//2))
        adb("shell","input","keyevent","123")
        adb("shell","input","keyevent",*(["67"]*(len(old_name)+5)))
        adb("shell","input","text",expected_name)
        time.sleep(1)
        provider=nodes()
        assert any(n.get("resource-id")=="android:id/title" and n.get("text")==expected_name for n in provider), "Filename was not explicitly changed"
        print("EXPLICIT_SECOND_FILENAME",expected_name,flush=True)
    candidates = [n for n in provider if "documentsui" in n.get("package","").lower() and n.get("clickable")=="true" and ("save" in n.get("resource-id","").lower() or n.get("text","").casefold() in ("save","сохранить"))]
    assert candidates, "visible picker lacks save button"
    bounds=list(map(int,re.findall(r"\d+",candidates[0].get("bounds",""))))
    adb("shell","input","tap",str((bounds[0]+bounds[2])//2),str((bounds[1]+bounds[3])//2))
    # The provider creates a file before the app's asynchronous writer returns.
    # Require genuine report bytes; capture size, permissions and read result.
    verified=False
    deadline=time.monotonic()+35
    new=[]
    while time.monotonic()<deadline:
        after=set(adb("shell","find","/sdcard/Download","/sdcard/Documents","-type","f",check=False).stdout.decode().splitlines())
        new=[p for p in (after-before) if p.startswith("/sdcard/") and p.endswith("/"+expected_name)]
        for p in new:
            info=adb("shell","ls","-l",shlex.quote(p),check=False)
            result=adb("shell","cat",shlex.quote(p),check=False)
            print("REPORT_READ",stage,p,info.stdout.decode(errors="replace").strip(),result.returncode,len(result.stdout),result.stderr.decode(errors="replace").strip(),repr(result.stdout[:100]))
            if b"Entries:" in result.stdout:
                assert b"f"*64 not in result.stdout, "synthetic key leaked in report"
                assert b"App version: 35.6.351" in result.stdout, "report belongs to wrong version"
                verified=True
                (OUTPUT/f"{stage}-report.txt").write_bytes(result.stdout)
                break
        if verified: break
        time.sleep(2)
    print("FILE_REPORT_VERIFIED",verified,new)
    print("PICKER_SAVE_OUTCOME",stage)
    observe(stage+"-saved")
    full=adb("logcat","-d",check=False).stdout.decode(errors="replace")
    matches="\\n".join(line for line in full.splitlines() if any(t in line.lower() for t in ("permission denial","openoutputstream","file not found","fileexception","save succeeded","failed to save","report","securityexception","obhodus")))
    (OUTPUT/f"{stage}-save-log.txt").write_text(matches[-60000:])
    print("SAVE_LOG",stage,matches[-12000:])
    # Leave both independently named synthetic reports in the disposable emulator.
    ensure(["Журнал ошибок","Сохранить"],True)
    return verified

launch_app()
for _ in range(2):
    tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
import_bundle(bundle("f","101","LTE-Permanent"))
open_settings()
tap("Журнал ошибок",contains=True)
first=launch_picker("fresh",True)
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
print('OBHODUS_351_JOURNAL_ACTUAL_FILE_BYTES PASS')
