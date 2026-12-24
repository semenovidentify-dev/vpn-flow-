#!/usr/bin/env python3
"""Compare the two immutable installed APKs, with no live room credentials."""
import os
import time
import installed_ui_regression as ui

tag = ui.PKG.split("pixel")[-1]
ui.launch_app()
for _ in range(2):
    ui.tap(["Продолжить","Принять","Согласен","Continue","Accept"],optional=True,wait=1)
ui.import_bundle(ui.bundle("f","101","LTE-Permanent"))
ui.screenshot("comparison-main-"+tag, ["Настройки"])
ui.launcher_screenshot_and_entry()
ui.adb("shell","dumpsys","gfxinfo",ui.PKG,"reset",check=False)
first = 0
for i in range(3):
    ui.open_settings()
    time.sleep(2)
    ui.screenshot(f"comparison-open-{tag}-{i}",["Настройки","Только на LTE"])
    done = ui.swipe_settled_settings()
    print("MOTION_COMPARE_ATTEMPT",tag,i,"first",done,flush=True)
    if done:
        first += 1
        ui.screenshot(f"comparison-dismiss-{tag}-{i}",["Настройки"])
        continue
    (ui.OUTPUT/f"failed-{tag}-{i}.png").write_bytes(ui.adb("exec-out","screencap","-p").stdout)
    (ui.OUTPUT/f"failed-{tag}-{i}.xml").write_bytes(ui.adb("exec-out","cat","/sdcard/obhodus-ui.xml").stdout)
    retry = ui.swipe_settled_settings()
    print("MOTION_COMPARE_ATTEMPT",tag,i,"retry",retry,flush=True)
    if not retry:
        ui.adb("shell","input","keyevent","4")
        time.sleep(2)
        assert ui.find(["Только на LTE"],True,3) is None
trace = ui.adb("shell","dumpsys","gfxinfo",ui.PKG,"framestats",check=False).stdout
(ui.OUTPUT/f"motion-compare-{tag}-framestats.txt").write_bytes(trace)
print("MOTION_COMPARE_RESULT",tag,first,"of 3 settled first attempts",flush=True)
assert first == 3, "Settled UI drag regression"
