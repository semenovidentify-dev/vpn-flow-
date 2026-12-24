#!/usr/bin/env python3
"""Exercise the actual downloaded ARM64 APK on Android; no live keys/network."""
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile
import time
import urllib.parse
import xml.etree.ElementTree as ET

PKG = "org.proofkit.app.vpnflowpixel340"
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
        (p/"AndroidManifest.xml").write_text("""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.clip340">
        <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35"/>
        <application android:label="Clipboard fixture"><activity android:name=".Fixture" android:exported="true"/></application></manifest>""")
        (p/"Fixture.java").write_text("""package test.obhodus.clip340;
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
              ((ClipboardManager)getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(
                ClipData.newPlainText("Synthetic UI fixture", getIntent().getStringExtra("payload") == null ? "https://fixture.ktalk.ru/test-room" : getIntent().getStringExtra("payload")));
              new Handler(Looper.getMainLooper()).postDelayed(()->finish(), 500);
            }
          }
        }""")
        (p/"classes").mkdir()
        (p/"dex").mkdir()
        sp.run(["javac", "-source", "8", "-target", "8", "-cp", str(jar), "-d", str(p/"classes"), str(p/"Fixture.java")], check=True)
        sp.run([str(tools/"d8"), "--min-api", "23", "--lib", str(jar), "--output", str(p/"dex"), str(p/"classes/test/obhodus/clip340/Fixture.class")], check=True)
        sp.run([str(tools/"aapt"), "package", "-f", "-M", str(p/"AndroidManifest.xml"), "-I", str(jar), "-F", str(p/"unsigned.apk")], check=True)
        sp.run([str(tools/"aapt"), "add", str(p/"unsigned.apk"), "classes.dex"], cwd=p/"dex", check=True)
        sp.run([str(tools/"zipalign"), "-f", "4", str(p/"unsigned.apk"), str(p/"aligned.apk")], check=True)
        sp.run(["keytool", "-genkeypair", "-noprompt", "-keystore", str(p/"fixture.jks"), "-storepass", "fixture340", "-keypass", "fixture340", "-alias", "fixture", "-keyalg", "RSA", "-keysize", "2048", "-validity", "1", "-dname", "CN=CI Fixture"], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        sp.run([str(tools/"apksigner"), "sign", "--ks", str(p/"fixture.jks"), "--ks-pass", "pass:fixture340", "--out", str(p/"fixture.apk"), str(p/"aligned.apk")], check=True)
        adb("install", str(p/"fixture.apk"), timeout=60)
        adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip340/.Fixture")
        time.sleep(2)

def set_clipboard(payload):
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip340/.Fixture", "--es", "payload", payload)
    time.sleep(2)

def open_reserve():
    tap(["Настройки", "Параметры", "Settings"], wait=10)
    if find(["Способ подключения"], True, 5) is None:
        tap(["Серверы", "Подключение", "Servers"], optional=True, wait=4)
    if find(["Способ подключения"], True, 5) is None:
        adb("shell", "input", "swipe", "540", "2000", "540", "750", "450")
    ensure(["Способ подключения"], True)
    tap("Настроить")
    ensure(["Резервные комнаты", "Вставить ссылку"], True)

def assert_absent(label):
    matches = [
        n for n in nodes() if n.get("package") == PKG and
        label in (n.get("text", ""), n.get("content-desc", ""))
    ]
    assert not matches, (label, candidates(matches))

def reserve_additional():
    ensure(["Выбрано · Контур.Толк"], True)
    # First wrong clipboard: no mutation of the explicit selection.
    set_clipboard("https://fake.example.invalid/not-a-room")
    tap("Вставить ссылку на комнату")
    ensure(["В буфере нет действительной HTTPS-ссылки", "Выбрано · Контур.Толк"], True)
    screenshot("05-invalid-room", ["В буфере нет действительной", "Контур.Толк"])
    # Correct replacement: explicit provider stays selected rather than resetting to auto.
    set_clipboard("https://fixture.ktalk.ru/test-room-two")
    tap("Вставить ссылку на комнату")
    ensure(["Ссылка заменена · Контур.Толк", "Выбрано · Контур.Толк"], True)
    # Adding a second provider must not override explicit selection either.
    set_clipboard("https://dion.vc/event/qa-room")
    tap("Вставить ссылку на комнату")
    ensure(["Комната добавлена · DION", "Выбрано · Контур.Толк"], True)
    # Kill the actual app process. The initial empty form must not silently return.
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(3)
    open_reserve()
    ensure(["Выбрано · Контур.Толк", "Контур.Толк", "DION"], True)
    screenshot("06-mode-persistent", ["Выбрано · Контур.Толк", "DION"])
    # Removing a different room preserves the mode; removing the selected one
    # returns to automatic when another room remains (not to an unavailable mode).
    tap("Убрать DION")
    ensure(["Выбрано · Контур.Толк"], True)
    assert_absent("Убрать DION")
    set_clipboard("https://dion.vc/event/qa-room-two")
    tap("Вставить ссылку на комнату")
    ensure(["Комната добавлена · DION", "Выбрано · Контур.Толк"], True)
    tap("Убрать Контур.Толк")
    ensure(["Выбрано · Автоматически", "DION"], True)
    assert_absent("Убрать Контур.Толк")
    screenshot("07-fallback", ["Выбрано · Автоматически", "DION"])
    tap("Убрать DION")
    ensure(["МТС Линк остаётся доступен."], True)
    assert_absent("Убрать DION")
    screenshot("08-empty-reserve", ["Резервные комнаты", "МТС Линк остаётся доступен."])
    print("OBHODUS_340_RESERVE_EDGE_CASES PASS")

if __name__ == "__main__":
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(3)
    # No system VPN activation is attempted. Only accept app disclosure if shown.
    for _ in range(2):
        tap(["Продолжить", "Принять", "Согласен", "Continue", "Accept"], optional=True, wait=1)
    uri = "olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/100200300/20300400500#" + "f"*64+"$UI Test"
    deep = "proofkit://add?url="+urllib.parse.quote(uri,safe="")
    result = adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", deep, "-p", PKG)
    assert b"Error:" not in result.stdout, result.stdout
    time.sleep(3)
    # Some import flows use a confirmation sheet.
    tap(["Импортировать", "Import"], optional=True, wait=2)
    if find(["UI Test"], True, 6) is not None:
        screenshot("01-home", ["UI Test"])
    tap(["Настройки", "Параметры", "Settings"], wait=10)
    if find(["Способ подключения"], True, 5) is None:
        tap(["Серверы", "Подключение", "Servers"], optional=True, wait=4)
    if find(["Способ подключения"], True, 5) is None:
        adb("shell", "input", "swipe", "540", "2000", "540", "750", "450")
    ensure(["Способ подключения"], True)
    tap("Настроить")
    screenshot("02-reserve-expanded", ["Резервные комнаты", "Вставить ссылку"])
    clipboard_fixture()
    tap("Вставить ссылку на комнату")
    ensure(["Контур.Толк", "Комната добавлена"], True)
    tap("Контур.Толк")
    screenshot("03-reserve-selected", ["Контур.Толк", "Применится при следующем подключении"])
    reserve_additional()
    tap("Готово", optional=True)
    if find(["Маршруты","Bypass routes"], True, 5) is None:
        adb("shell","input","keyevent","4")
    if find(["Маршруты","Bypass routes"], True, 5) is None:
        tap(["Настройки", "Параметры", "Settings"], optional=True, wait=3)
    tap(["Маршруты", "Routing", "Bypass routes"], wait=8)
    if find(["Маршруты"], True, 3) is not None:
        screenshot("04-routing", ["Маршруты", "Исключения", "Домен, IP или подсеть"])
    else:
        screenshot("04-routing", ["Bypass routes", "Exceptions", "Domain, IP or subnet"])
    print("OBHODUS_340_INSTALLED_UI PASS")
