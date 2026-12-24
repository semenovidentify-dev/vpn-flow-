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

PKG = "org.proofkit.app.vpnflowpixel342"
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
        (p/"AndroidManifest.xml").write_text("""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.clip342">
        <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35"/>
        <application android:label="Clipboard fixture"><activity android:name=".Fixture" android:exported="true"/></application></manifest>""")
        (p/"Fixture.java").write_text("""package test.obhodus.clip342;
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
        sp.run([str(tools/"d8"), "--min-api", "23", "--lib", str(jar), "--output", str(p/"dex"), str(p/"classes/test/obhodus/clip342/Fixture.class")], check=True)
        sp.run([str(tools/"aapt"), "package", "-f", "-M", str(p/"AndroidManifest.xml"), "-I", str(jar), "-F", str(p/"unsigned.apk")], check=True)
        sp.run([str(tools/"aapt"), "add", str(p/"unsigned.apk"), "classes.dex"], cwd=p/"dex", check=True)
        sp.run([str(tools/"zipalign"), "-f", "4", str(p/"unsigned.apk"), str(p/"aligned.apk")], check=True)
        sp.run(["keytool", "-genkeypair", "-noprompt", "-keystore", str(p/"fixture.jks"), "-storepass", "fixture342", "-keypass", "fixture342", "-alias", "fixture", "-keyalg", "RSA", "-keysize", "2048", "-validity", "1", "-dname", "CN=CI Fixture"], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        sp.run([str(tools/"apksigner"), "sign", "--ks", str(p/"fixture.jks"), "--ks-pass", "pass:fixture342", "--out", str(p/"fixture.apk"), str(p/"aligned.apk")], check=True)
        adb("install", str(p/"fixture.apk"), timeout=60)
        adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip342/.Fixture")
        time.sleep(2)

def set_clipboard(payload):
    adb("shell", "am", "start", "-W", "-n", "test.obhodus.clip342/.Fixture", "--es", "payload", shlex.quote(payload))
    time.sleep(2)

def open_reserve():
    tap(["Настройки", "Параметры", "Settings"], wait=10)
    ensure(["Только мобильная сеть", "Настроить"], True)
    assert find(["Заменить", "Заменить ключ"], False, 2) is None
    if not (OUTPUT/"01-settings.png").exists(): screenshot("01-settings", ["Только мобильная сеть", "Настроить"])
    tap("Способ подключения", contains=True)
    ensure(["Резервные комнаты", "Вставить ключ или ссылку"], True)

def selected(label):
    # Check the effective persisted selection on the main settings row, rather
    # than device-dependent radio accessibility flags inside a Compose Dialog.
    tap("Закрыть")
    ensure(["Способ подключения", label], True)
    tap("Способ подключения", contains=True)
    ensure(["Резервные комнаты", "Вставить ключ или ссылку"], True)

def reserve_regression():
    clipboard_fixture()
    tap("Вставить ключ или ссылку")
    ensure(["Контур.Толк", "Комната добавлена"], True)
    tap("Контур.Толк")
    selected("Контур.Толк")
    room = "https://fixture.ktalk.ru/test-room-two"
    # Same key as the primary profile; use full Manager format.
    valid = "olcrtc://ktalk?datachannel@" + room + "#" + "f"*64 + "$KTalk"
    set_clipboard(valid)
    tap("Вставить ключ или ссылку")
    ensure(["Ссылка заменена · Контур.Толк"], True)
    screenshot("02-import-full-key", ["Ссылка заменена · Контур.Толк"])
    selected("Контур.Толк")
    mismatch = "olcrtc://ktalk?datachannel@" + room + "#" + "a"*64 + "$KTalk"
    set_clipboard(mismatch)
    tap("Вставить ключ или ссылку")
    ensure(["Ключ или ссылка не подходят к текущему подключению."], True)
    screenshot("03-rejected-other-key", ["Ключ или ссылка не подходят"])
    selected("Контур.Толк")
    set_clipboard("https://dion.vc/event/qa-room")
    tap("Вставить ключ или ссылку")
    ensure(["Комната добавлена · DION"], True)
    selected("Контур.Толк")
    adb("shell", "am", "force-stop", PKG)
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(3)
    open_reserve()
    selected("Контур.Толк")
    tap("Убрать DION")
    selected("Контур.Толк")
    tap("Убрать Контур.Толк")
    ensure(["МТС Линк остаётся доступен."], True)
    screenshot("04-empty-reserve", ["Резервные комнаты", "МТС Линк остаётся доступен."])
    tap("Закрыть")
    tap("Настроить")
    ensure(["Подключение", "Заменить ключ", "Способ подключения"], True)
    screenshot("04-account-detail", ["Подключение", "Заменить ключ"])
    tap("Способ подключения", contains=False)
    ensure(["Резервные комнаты", "Вставить ключ или ссылку"], True)
    print("OBHODUS_342_RESERVE_UI PASS")

def replace_account():
    # A previous account with a KTalk backup must not leak its backup to a
    # replacement account. All credentials below are synthetic test values.
    tap("Способ подключения", contains=True)
    set_clipboard("olcrtc://ktalk?datachannel@https://fixture.ktalk.ru/old-test-room#" + "f"*64 + "$KTalk")
    tap("Вставить ключ или ссылку")
    ensure(["Комната добавлена · Контур.Толк"], True)
    tap("Контур.Толк")
    selected("Контур.Толк")
    tap("Закрыть")
    tap("Настроить")
    ensure(["Подключение", "Заменить ключ", "UI Test"], True)
    set_clipboard("invalid fixture text")
    tap("Заменить ключ")
    time.sleep(2)
    ensure(["Подключение", "Заменить ключ", "UI Test"], True)
    # Valid primary replacement must use the existing transactional handler.
    new_uri = "olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/100200301/20300400501#" + "e"*64 + "$UI Replaced"
    set_clipboard(new_uri)
    tap("Заменить ключ")
    ensure(["Настройки", "UI Replaced", "Настроить"], True)
    assert find(["UI Test"], False, 2) is None
    screenshot("06-key-replaced", ["UI Replaced", "Настроить"])
    tap("Способ подключения", contains=True)
    ensure(["МТС Линк остаётся доступен.", "Резервные комнаты"], True)
    assert find(["Убрать Контур.Толк"], False, 2) is None
    tap("Закрыть")
    print("OBHODUS_342_ACCOUNT_REPLACE_TRANSACTION PASS")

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
    open_reserve()
    reserve_regression()
    tap("Закрыть")
    tap(["Маршруты", "Routing", "Bypass routes"], wait=8)
    screenshot("05-routing", ["Маршруты", "Исключения", "Домен, IP или подсеть"])
    adb("shell", "input", "keyevent", "4")
    ensure(["Настройки", "Настроить"], True)
    replace_account()
    print("OBHODUS_342_INSTALLED_UI PASS")
