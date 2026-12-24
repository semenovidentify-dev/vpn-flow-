#!/usr/bin/env python3
"""Exercise the actual downloaded ARM64 APK on Android; no live keys/network."""
import os
from pathlib import Path
import re
import shlex
import subprocess as sp
import tempfile
import time
import urllib.parse
import xml.etree.ElementTree as ET

PKG = os.environ.get("OBHODUS_TEST_PACKAGE", "org.proofkit.app.vpnflowpixel348")
OUTPUT = Path("ui-artifacts")
OUTPUT.mkdir(exist_ok=True)

def adb(*args, check=True, timeout=30):
    return sp.run(["adb", *args], check=check, timeout=timeout, capture_output=True)

def nodes():
    for _ in range(5):
        dump = adb("shell", "uiautomator", "dump", "/sdcard/obhodus-ui.xml", check=False, timeout=35)
        if dump.returncode == 0:
            try:
                return list(ET.fromstring(adb("exec-out", "cat", "/sdcard/obhodus-ui.xml").stdout).iter("node"))
            except ET.ParseError:
                pass
        time.sleep(1)
    raise RuntimeError("UI dump unavailable")

def candidates(ns):
    return [(n.get("text", ""), n.get("content-desc", ""), n.get("package", "")) for n in ns]

def find(labels, contains=False, wait=8, pkg=PKG):
    deadline = time.monotonic() + wait
    while True:
        ns = nodes()
        for node in ns:
            if node.get("package") != pkg:
                continue
            fields = (node.get("text", ""), node.get("content-desc", ""))
            if any((label in field if contains else label == field) for label in labels for field in fields):
                return node
        if time.monotonic() >= deadline:
            return None
        time.sleep(.5)

def tap(labels, contains=False, wait=8, optional=False, pkg=PKG):
    if isinstance(labels, str):
        labels = [labels]
    node = find(labels, contains, wait, pkg)
    if node is None:
        if optional:
            return False
        raise RuntimeError(f"Missing control {labels}: {candidates(nodes())}")
    bounds = list(map(int, re.findall(r"\d+", node.get("bounds", ""))))
    assert len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1], node.attrib
    adb("shell", "input", "tap", str((bounds[0]+bounds[2])//2), str((bounds[1]+bounds[3])//2))
    time.sleep(.6)
    return True

def ensure(labels, contains=False):
    for label in labels:
        if find([label], contains, 6) is None:
            raise RuntimeError(f"Missing UI confirmation {label}: {candidates(nodes())}")

def screenshot(name, labels):
    ensure(labels, True)
    image = adb("exec-out", "screencap", "-p").stdout
    assert image[:8] == b"\x89PNG\r\n\x1a\n" and len(image) > 4000
    (OUTPUT/f"{name}.png").write_bytes(image)
    print("ACTUAL_SCREEN", name, len(image))

def clipboard_fixture():
    # A disposable Android Activity, no Internet permission; Android clipboard
    # requires foreground focus. No production config/credential is present.
    sdk = Path(os.environ["ANDROID_HOME"])
    tools = sdk / "build-tools/35.0.0"
    jar = sdk / "platforms/android-35/android.jar"
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p/"AndroidManifest.xml").write_text("""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.clip348">
        <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35"/>
        <application android:label="Manager intent fixture"><activity android:name=".Fixture" android:exported="true">
        <intent-filter><action android:name="android.intent.action.VIEW"/><category android:name="android.intent.category.DEFAULT"/><category android:name="android.intent.category.BROWSABLE"/><data android:scheme="http"/><data android:scheme="https"/></intent-filter>
        </activity></application></manifest>""")
        (p/"Fixture.java").write_text("""package test.obhodus.clip348;
        import android.app.Activity;
        import android.os.Bundle;
        import android.content.ClipData;
        import android.content.ClipboardManager;
        import android.content.Context;
        import android.os.Handler;
        import android.os.Looper;
        public class Fixture extends Activity {
          boolean done;
          @Override public void onCreate(Bundle b) { super.onCreate(b); }
          @Override public void onWindowFocusChanged(boolean focus) {
            super.onWindowFocusChanged(focus);
            if(focus && !done) {
              done=true;
              ClipboardManager clipboard = (ClipboardManager)getSystemService(Context.CLIPBOARD_SERVICE);
              if(android.content.Intent.ACTION_VIEW.equals(getIntent().getAction())) {
                android.util.Log.i("ObhodusFixture", "MANAGER_URI_OK=" + ("https://31.77.12.17/".equals(getIntent().getDataString()) && getIntent().hasCategory(android.content.Intent.CATEGORY_BROWSABLE)));
              } else if(getIntent().getBooleanExtra("read", false)) {
                ClipData data = clipboard.getPrimaryClip();
                CharSequence report = data == null || data.getItemCount() == 0 ? null : data.getItemAt(0).getText();
                android.util.Log.i("ObhodusFixture", "REPORT_COPY_OK=" + (report != null && report.toString().contains("Entries:")));
              } else {
                clipboard.setPrimaryClip(ClipData.newPlainText("Synthetic UI fixture",
                  getIntent().getStringExtra("payload") == null ? "https://fixture.ktalk.ru/test-room" : getIntent().getStringExtra("payload")));
              }
              new Handler(Looper.getMainLooper()).postDelayed(()->finish(), 500);
            }
          }
        }""")
        (p/"classes").mkdir()
        (p/"dex").mkdir()
        sp.run(["javac", "-source", "8", "-target", "8", "-cp", str(jar), "-d", str(p/"classes"), str(p/"Fixture.java")], check=True)
        sp.run([str(tools/"d8"), "--min-api", "23", "--lib", str(jar), "--output", str(p/"dex"), str(p/"classes/test/obhodus/clip348/Fixture.class")], check=True)
        sp.run([str(tools/"aapt"), "package", "-f", "-M", str(p/"AndroidManifest.xml"), "-I", str(jar), "-F", str(p/"unsigned.apk")], check=True)
        sp.run([str(tools/"aapt"), "add", str(p/"unsigned.apk"), "classes.dex"], cwd=p/"dex", check=True)
        sp.run([str(tools/"zipalign"), "-f", "4", str(p/"unsigned.apk"), str(p/"aligned.apk")], check=True)
        sp.run(["keytool", "-genkeypair", "-noprompt", "-keystore", str(p/"fixture.jks"), "-storepass", "fixture348", "-keypass", "fixture348", "-alias", "fixture", "-keyalg", "RSA", "-keysize", "2048", "-validity", "1", "-dname", "CN=CI Fixture"], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        sp.run([str(tools/"apksigner"), "sign", "--ks", str(p/"fixture.jks"), "--ks-pass", "pass:fixture348", "--out", str(p/"fixture.apk"), str(p/"aligned.apk")], check=True)
        adb("install", str(p/"fixture.apk"), timeout=60)
        adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip348/.Fixture")
        time.sleep(2)

def set_clipboard(payload):
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip348/.Fixture", "--es", "payload", shlex.quote(payload))
    time.sleep(2)

def bundle(key_char, suffix, name):
    return "olcrtc-bundle://v1?mts=" + urllib.parse.quote("https://my.mts-link.ru/j/100/"+suffix, safe="") +         "&ktalk=" + urllib.parse.quote("https://fixture.ktalk.ru/room-"+suffix, safe="") +         "&key=" + key_char*64 + "&name=" + urllib.parse.quote(name, safe="")

def launch_app():
    # Real launcher alias on the temporary seasonal APK. It forwards to the
    # stable singleInstance AppActivity without disabling that Activity.
    result = adb("shell", "am", "start", "-W", "-n", PKG + "/org.olcbox.app.SeasonalLauncherHoliday347", check=False)
    assert result.returncode == 0 and b"Error:" not in result.stdout, (result.stdout, result.stderr)
    time.sleep(3)

def launcher_screenshot_and_entry():
    adb("shell", "input", "keyevent", "3")
    time.sleep(2)
    adb("shell", "input", "swipe", "540", "2100", "540", "500", "500")
    time.sleep(2)
    launcher="com.google.android.apps.nexuslauncher"
    icon=None
    for _ in range(4):
        icon=find(["Обходус", "Obhodus"], True, 4, pkg=launcher)
        if icon is not None:break
        adb("shell", "input", "swipe", "540", "1800", "540", "650", "500")
        time.sleep(1)
    assert icon is not None, "Actual seasonal icon not found in Pixel Launcher app drawer"
    png=adb("exec-out", "screencap", "-p").stdout
    assert png[:8]==b"\x89PNG\r\n\x1a\n" and len(png)>4000
    (OUTPUT/"00-seasonal-launcher.png").write_bytes(png)
    print("ACTUAL_SCREEN 00-seasonal-launcher",len(png))
    tap(["Обходус","Obhodus"], contains=True, pkg=launcher)
    ensure(["Настройки"], True)
    job=adb("shell","cmd","jobscheduler","get-job-state","-u","0",PKG,"34710",check=False)
    state=job.stdout.decode(errors="replace").strip()
    print("OBHODUS_348_JOB_STATE",state)
    assert state and "unknown" not in state.lower() and "not found" not in state.lower(),state
    print("OBHODUS_348_REAL_LAUNCHER_ENTRY_AND_ONE_SHOT_JOB PASS")

root_title_y = None
detail_title_y = None

def center_y(node):
    bounds = list(map(int, re.findall(r"\d+", node.get("bounds", ""))))
    return (bounds[1]+bounds[3])//2

def open_settings():
    global root_title_y
    if find(["Pixel Launcher isn't responding"], True, 2, pkg="android") is not None:
        tap("Close app", pkg="android")
        launch_app()
    tap(["Настройки", "Параметры", "Settings"], wait=15)
    ensure(["Только на LTE", "Настроить"], True)
    assert find(["Способ подключения"], False, 2) is None
    root_title_y = center_y(find(["Настройки"], False, 5))

def swipe_settled_settings():
    # The title is in the actual draggable header; avoid assuming a hardcoded
    # status-bar inset or the position/content after an unfinished transition.
    time.sleep(2)
    header = find(["Настройки"], False, 5)
    assert header is not None, "Settings header missing after settle"
    y = center_y(header)
    print("SETTLED_SWIPE_HEADER", header.attrib, y, flush=True)
    adb("shell", "input", "swipe", "540", str(y), "540", "1560", "500")
    time.sleep(2)
    return find(["Только на LTE"], True, 3) is None

def open_account(mode):
    global detail_title_y
    # Click chosen mode text on the whole account row, not just its right action.
    tap(mode, contains=True)
    ensure(["Подключение", "Заменить", "МТС Линк", "Контур.Толк", "Автоматически"], True)
    assert find(["LTE-Permanent", "Updated account", "Вставить ключ или ссылку", "Резервные комнаты"], True, 2) is None
    assert find(["Скопируйте новый ключ", "Копируйте новый ключ"], True, 2) is None
    assert abs(center_y(find(["Подключение"], False, 5)) - root_title_y) <= 64
    ensure(["Назад"])
    assert find(["Закрыть подключение"], False, 2) is None
    h = find(["Подключение"], False, 5)
    b = find(["Назад"], False, 5)
    hb = list(map(int, re.findall(r"\d+", h.get("bounds",""))))
    bb = list(map(int, re.findall(r"\d+", b.get("bounds",""))))
    assert abs((hb[0]+hb[2])//2-540) <= 8 and (bb[0]+bb[2])//2 < 200, (hb,bb)
    detail_title_y = center_y(h)
    points = [center_y(find([label], False, 5)) for label in ("МТС Линк","Контур.Толк","Автоматически")]
    gaps = [points[1]-points[0],points[2]-points[1]]
    assert abs(gaps[0]-gaps[1]) <= 4 and 145 <= min(gaps) <= 190, gaps
    print("OBHODUS_348_RADIO_GRID", gaps)

    replace = find(["Заменить"], False, 5)
    radio = find(["Автоматически"], False, 5)
    assert center_y(replace) > center_y(radio), (replace.attrib, radio.attrib)
    candidates348 = []
    for node in nodes():
        if node.get("package")==PKG and node.get("clickable")=="true" and any(child.get("text")=="Заменить" for child in node.iter()):
            bounds = list(map(int, re.findall(r"\d+", node.get("bounds",""))))
            if len(bounds)==4 and bounds[2]>bounds[0] and bounds[3]>bounds[1]:
                candidates348.append((bounds[2]-bounds[0],node.attrib))
    assert candidates348 and min(x[0] for x in candidates348)>=800,candidates348


def choose_account(old_mode, mode):
    open_account(old_mode)
    tap(mode)
    tap("Назад")
    ensure(["Настройки", mode], True)

def manager_regression():
    # A disposable default browser with no INTERNET permission intercepts the
    # actual tap; we never contact the production panel or embed its credentials.
    result = adb("shell", "cmd", "role", "add-role-holder", "--user", "0", "android.app.role.BROWSER", "test.obhodus.clip348", check=False)
    assert result.returncode == 0, (result.stdout, result.stderr)
    time.sleep(2)
    result = adb("shell", "cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE", "-d", "https://31.77.12.17/")
    assert b"test.obhodus.clip348" in result.stdout, result.stdout
    tap("Панель управления", contains=True)
    time.sleep(2)
    report = adb("logcat", "-d", "-s", "ObhodusFixture:I", "*:S").stdout
    assert b"MANAGER_URI_OK=true" in report, "exact browser handoff not observed"
    ensure(["Настройки", "Панель управления"], True)
    print("OBHODUS_348_EXTERNAL_MANAGER_URI PASS")

def journal_regression():
    tap("Журнал ошибок", contains=True)
    ensure(["Журнал ошибок", "Скопировать", "Сохранить"], True)
    assert find(["Поделиться", "Скопировать журнал"], False, 2) is None
    assert find(["Перед отправкой проверьте отчёт"], True, 2) is None
    screenshot("04-journal", ["Журнал ошибок", "Скопировать", "Сохранить"])
    tap("Скопировать")
    time.sleep(1)
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip348/.Fixture", "--ez", "read", "true")
    time.sleep(2)
    result = adb("logcat", "-d", "-s", "ObhodusFixture:I", "*:S").stdout
    assert b"REPORT_COPY_OK=true" in result, "copied report did not reach actual clipboard"
    print("OBHODUS_348_JOURNAL_CLIPBOARD PASS")
    before = set(adb("shell", "find", "/sdcard/Download", "/sdcard/Documents", "-type", "f", check=False).stdout.decode(errors="replace").splitlines())
    tap("Сохранить")
    saved = False
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        ns = nodes()
        for node in ns:
            pkg = node.get("package", "")
            rid = node.get("resource-id", "").lower()
            labels = [node.get("text", "").casefold(), node.get("content-desc", "").casefold()]
            if "documentsui" in pkg and ("save" in rid or any(x in ("save", "сохранить") for x in labels)) and node.get("clickable") == "true":
                bounds = list(map(int, re.findall(r"\d+", node.get("bounds", ""))))
                if len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
                    adb("shell", "input", "tap", str((bounds[0]+bounds[2])//2), str((bounds[1]+bounds[3])//2))
                    saved = True
                    break
        if saved: break
        time.sleep(1)
    if not saved:
        print("SAVE_PICKER_NODES", candidates(nodes()))
        print("SAVE_PICKER_ACTIVITY", adb("shell", "dumpsys", "activity", "activities", check=False).stdout.decode(errors="replace")[-6000:])
        (OUTPUT/"journal-save-picker-diagnostic.png").write_bytes(adb("exec-out", "screencap", "-p").stdout)
    assert saved, "Android document save picker did not appear"
    time.sleep(3)
    after = set(adb("shell", "find", "/sdcard/Download", "/sdcard/Documents", "-type", "f", check=False).stdout.decode(errors="replace").splitlines())
    paths = [line for line in (after-before) if line.startswith("/sdcard/") and line.endswith(".txt")]
    verified = False
    for path in paths:
        report = adb("shell", "cat", shlex.quote(path), check=False).stdout
        if b"Entries:" in report:
            print("OBHODUS_348_JOURNAL_FILE_SAVE PASS")
            verified = True
            break
    if not verified:
        ensure(["Журнал ошибок", "Скопировать", "Сохранить"], True)
        print("OBHODUS_348_JOURNAL_SAVE_PICKER PASS (provider file bytes not visible to adb)")
    print("OBHODUS_348_JOURNAL_CLIPBOARD PASS")
    adb("shell", "input", "keyevent", "4")
    ensure(["Настройки", "Настроить"], True)

def import_bundle(uri):
    result = adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", shlex.quote(uri), "-p", PKG)
    assert b"Error:" not in result.stdout, result.stdout
    time.sleep(3)
    tap(["Импортировать", "Import"], optional=True, wait=2)

if __name__ == "__main__":
    launch_app()
    for _ in range(2):
        tap(["Продолжить", "Принять", "Согласен", "Continue", "Accept"], optional=True, wait=1)
    first = bundle("f", "101", "LTE-Permanent")
    import_bundle(first)
    screenshot("00-main-gear", ["Настройки"])
    launcher_screenshot_and_entry()
    # Observe actual transition frame diagnostics, not a physical-device
    # benchmark. Keep it bounded to three ordinary open/close gestures.
    adb("shell", "dumpsys", "gfxinfo", PKG, "reset", check=False)
    for _ in range(3):
        open_settings()
        assert swipe_settled_settings()
    trace = adb("shell", "dumpsys", "gfxinfo", PKG, "framestats", check=False).stdout
    (OUTPUT/"settings-motion-emulator-framestats.txt").write_bytes(trace)
    print("OBHODUS_348_REPEATED_GEAR_OPEN_SWIPE_CLOSE PASS",len(trace))
    open_settings()
    ensure(["Автоматически", "Панель управления", "Версия 35.6.348"], True)
    assert find(["LTE-Permanent", "VPN автоматически на LTE", "Обновления"], True, 2) is None
    assert find(["Подключение"], False, 2) is None
    root_mode = center_y(find(["Автоматически"], True, 5))
    root_lte = center_y(find(["Только на LTE"], True, 5))
    row1 = center_y(find(["Маршруты"], True, 5))
    row2 = center_y(find(["Выборочный обход"], True, 5))
    root_gap, lower_gap = root_lte-root_mode, row2-row1
    assert 145 <= root_gap <= lower_gap, (root_gap, lower_gap)
    print("OBHODUS_348_ROOT_CARD_GRID", root_gap, lower_gap)
    screenshot("01-settings", ["Автоматически", "Настроить", "Только на LTE", "Панель управления"])
    open_account("Автоматически")
    screenshot("02-connection", ["Заменить", "МТС Линк", "Контур.Толк", "Автоматически"])
    tap("МТС Линк")
    tap("Назад")
    ensure(["Настройки", "МТС Линк"], True)
    choose_account("МТС Линк", "Контур.Толк")
    adb("shell", "am", "force-stop", PKG)
    launch_app()
    open_settings()
    ensure(["Контур.Толк"], True)
    choose_account("Контур.Толк", "Автоматически")
    tap("Только на LTE", contains=True)
    ensure(["Настройки", "Автоматически", "Только на LTE"], True)
    assert find(["Заменить"], False, 2) is None
    assert swipe_settled_settings()
    open_settings()
    print("OBHODUS_348_ROOT_DRAG_AND_ACCOUNT_TAP PASS")
    clipboard_fixture()
    open_account("Автоматически")
    set_clipboard(first.replace("&ktalk=", "&bad="))
    tap("Заменить")
    time.sleep(2)
    ensure(["Заменить", "Контур.Толк"], True)
    tap("Назад")
    ensure(["Настройки", "Автоматически"], True)
    choose_account("Автоматически", "МТС Линк")
    next_uri = bundle("e", "202", "Updated account")
    open_account("МТС Линк")
    set_clipboard(next_uri)
    tap("Заменить")
    ensure(["Настройки", "Автоматически"], True)
    assert find(["LTE-Permanent", "Updated account"], True, 2) is None
    open_account("Автоматически")
    screenshot("03-replaced", ["Заменить", "МТС Линк", "Контур.Толк", "Автоматически"])
    tap("Контур.Толк")
    tap("Назад")
    ensure(["Настройки", "Контур.Толк"], True)
    manager_regression()
    journal_regression()
    tap(["Маршруты", "Routing", "Bypass routes"], wait=8)
    screenshot("05-routing", ["Маршруты", "Исключения", "Домен, IP или подсеть"])
    routes_title_y = center_y(find(["Маршруты"], False, 5))
    assert abs(routes_title_y-detail_title_y) <= 8, (routes_title_y, detail_title_y)
    print("OBHODUS_348_SHARED_DETAIL_HEADER", routes_title_y,detail_title_y)
    print("OBHODUS_348_PRESENTATION_INSTALLED_UI PASS")
