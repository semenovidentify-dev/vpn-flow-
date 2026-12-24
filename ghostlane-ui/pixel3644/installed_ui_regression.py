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

PKG = "org.proofkit.app.vpnflowpixel344"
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
        (p/"AndroidManifest.xml").write_text("""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.clip344">
        <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35"/>
        <application android:label="Clipboard fixture"><activity android:name=".Fixture" android:exported="true"/></application></manifest>""")
        (p/"Fixture.java").write_text("""package test.obhodus.clip344;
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
              if(getIntent().getBooleanExtra("read", false)) {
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
        sp.run([str(tools/"d8"), "--min-api", "23", "--lib", str(jar), "--output", str(p/"dex"), str(p/"classes/test/obhodus/clip344/Fixture.class")], check=True)
        sp.run([str(tools/"aapt"), "package", "-f", "-M", str(p/"AndroidManifest.xml"), "-I", str(jar), "-F", str(p/"unsigned.apk")], check=True)
        sp.run([str(tools/"aapt"), "add", str(p/"unsigned.apk"), "classes.dex"], cwd=p/"dex", check=True)
        sp.run([str(tools/"zipalign"), "-f", "4", str(p/"unsigned.apk"), str(p/"aligned.apk")], check=True)
        sp.run(["keytool", "-genkeypair", "-noprompt", "-keystore", str(p/"fixture.jks"), "-storepass", "fixture344", "-keypass", "fixture344", "-alias", "fixture", "-keyalg", "RSA", "-keysize", "2048", "-validity", "1", "-dname", "CN=CI Fixture"], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        sp.run([str(tools/"apksigner"), "sign", "--ks", str(p/"fixture.jks"), "--ks-pass", "pass:fixture344", "--out", str(p/"fixture.apk"), str(p/"aligned.apk")], check=True)
        adb("install", str(p/"fixture.apk"), timeout=60)
        adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip344/.Fixture")
        time.sleep(2)

def set_clipboard(payload):
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip344/.Fixture", "--es", "payload", shlex.quote(payload))
    time.sleep(2)

def bundle(key_char, suffix, name):
    return "olcrtc-bundle://v1?mts=" + urllib.parse.quote("https://my.mts-link.ru/j/100/"+suffix, safe="") +         "&ktalk=" + urllib.parse.quote("https://fixture.ktalk.ru/room-"+suffix, safe="") +         "&key=" + key_char*64 + "&name=" + urllib.parse.quote(name, safe="")

def launch_app():
    # Direct package launch avoids the Pixel Launcher/monkey dependency.
    result = adb("shell", "am", "start", "-W", "-n", PKG + "/org.olcbox.app.AppActivity", check=False)
    if result.returncode != 0:
        print("Explicit app launch:", result.stdout.decode(errors="replace"), result.stderr.decode(errors="replace"))
        result = adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1", check=False)
    assert result.returncode == 0 and b"Error:" not in result.stdout, (result.stdout, result.stderr)
    time.sleep(3)

root_title_y = None

def center_y(node):
    bounds = list(map(int, re.findall(r"\d+", node.get("bounds", ""))))
    return (bounds[1]+bounds[3])//2

def open_settings():
    global root_title_y
    if find(["Pixel Launcher isn't responding"], True, 2, pkg="android") is not None:
        tap("Close app", pkg="android")
        launch_app()
    tap(["Настройки", "Параметры", "Settings"], wait=15)
    ensure(["Только мобильная сеть", "Настроить"], True)
    assert find(["Способ подключения"], False, 2) is None
    root_title_y = center_y(find(["Настройки"], False, 5))

def open_account(name):
    # The whole account row is one semantic click target, not a nested button.
    tap(name, contains=True)
    ensure(["Подключение", "Заменить", name, "МТС Линк", "Контур.Толк", "Автоматически"], True)
    assert find(["Вставить ключ или ссылку", "Резервные комнаты"], False, 2) is None
    assert find(["Скопируйте новый ключ", "Копируйте новый ключ"], True, 2) is None
    assert abs(center_y(find(["Подключение"], False, 5)) - root_title_y) <= 64
    ensure(["Назад"])

def choose_account(name, mode):
    open_account(name)
    tap(mode)
    tap("Назад")
    ensure(["Настройки", name, mode], True)

def journal_regression():
    tap("Журнал ошибок", contains=True)
    ensure(["Журнал ошибок", "Скопировать", "Сохранить"], True)
    assert find(["Поделиться", "Скопировать журнал"], False, 2) is None
    assert find(["Перед отправкой проверьте отчёт"], True, 2) is None
    screenshot("04-journal", ["Журнал ошибок", "Скопировать", "Сохранить"])
    tap("Скопировать")
    time.sleep(1)
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip344/.Fixture", "--ez", "read", "true")
    time.sleep(2)
    result = adb("logcat", "-d", "-s", "ObhodusFixture:I", "*:S").stdout
    assert b"REPORT_COPY_OK=true" in result, "copied report did not reach actual clipboard"
    print("OBHODUS_344_JOURNAL_CLIPBOARD PASS")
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
            print("OBHODUS_344_JOURNAL_FILE_SAVE PASS")
            verified = True
            break
    if not verified:
        ensure(["Журнал ошибок", "Скопировать", "Сохранить"], True)
        print("OBHODUS_344_JOURNAL_SAVE_PICKER PASS (provider file bytes not visible to adb)")
    print("OBHODUS_344_JOURNAL_CLIPBOARD PASS")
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
    open_settings()
    ensure(["LTE-Permanent", "Автоматически"], True)
    screenshot("01-settings", ["LTE-Permanent", "Автоматически", "Настроить"])
    if os.environ.get("OBHODUS_JOURNAL_ONLY") == "1":
        clipboard_fixture()
        journal_regression()
        tap(["Маршруты", "Routing", "Bypass routes"], wait=8)
        screenshot("05-routing", ["Маршруты", "Исключения", "Домен, IP или подсеть"])
        print("OBHODUS_344_JOURNAL_AND_ROUTING PASS")
        raise SystemExit(0)
    open_account("LTE-Permanent")
    screenshot("02-combined-account", ["Заменить", "МТС Линк", "Контур.Толк", "Автоматически"])
    tap("МТС Линк")
    tap("Назад")
    ensure(["Настройки", "LTE-Permanent", "МТС Линк"], True)
    choose_account("LTE-Permanent", "Контур.Толк")
    adb("shell", "am", "force-stop", PKG)
    launch_app()
    open_settings()
    ensure(["LTE-Permanent", "Контур.Толк"], True)
    choose_account("LTE-Permanent", "Автоматически")
    tap("Только мобильная сеть", contains=True)
    ensure(["Настройки", "LTE-Permanent", "Только мобильная сеть"], True)
    assert find(["Заменить"], False, 2) is None
    adb("shell", "input", "swipe", "540", "220", "540", "1560", "500")
    time.sleep(2)
    assert find(["Только мобильная сеть"], True, 3) is None
    open_settings()
    print("OBHODUS_344_ROOT_DRAG_AND_ACCOUNT_TAP PASS")
    clipboard_fixture()
    open_account("LTE-Permanent")
    set_clipboard(first.replace("&ktalk=", "&bad="))
    tap("Заменить")
    time.sleep(2)
    ensure(["Заменить", "LTE-Permanent", "Контур.Толк"], True)
    tap("Назад")
    ensure(["Настройки", "LTE-Permanent", "Автоматически"], True)
    next_uri = bundle("e", "202", "Updated account")
    open_account("LTE-Permanent")
    set_clipboard(next_uri)
    tap("Заменить")
    ensure(["Настройки", "Updated account", "Автоматически"], True)
    assert find(["LTE-Permanent"], False, 2) is None
    open_account("Updated account")
    screenshot("03-combined-replaced", ["Updated account", "Заменить", "МТС Линк", "Контур.Толк", "Автоматически"])
    tap("Контур.Толк")
    tap("Назад")
    ensure(["Настройки", "Updated account", "Контур.Толк"], True)
    journal_regression()
    tap(["Маршруты", "Routing", "Bypass routes"], wait=8)
    screenshot("05-routing", ["Маршруты", "Исключения", "Домен, IP или подсеть"])
    print("OBHODUS_344_COMBINED_INSTALLED_UI PASS")
