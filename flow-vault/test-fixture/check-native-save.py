#!/usr/bin/env python3
"""CI clean emulator only. Never run against a personal device. All credentials fake."""
import os
import re
import subprocess as sp
import time
import xml.etree.ElementTree as ET

VAULT = "media.semenov.flow.vault"
FIXTURE = "media.semenov.vaultfixture"
PROVIDER = VAULT + "/.VaultAutofillService"
def adb(*args):
    return sp.check_output(["adb", *args], text=True, stderr=sp.STDOUT).strip()
def shell(*args):
    return adb("shell", *args)
def nodes():
    shell("uiautomator", "dump", "/sdcard/flow-vault-fixture-ui.xml")
    return list(ET.fromstring(shell("cat", "/sdcard/flow-vault-fixture-ui.xml")).iter("node"))
def wait_for(predicate, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            found = predicate(nodes())
            # XML Element leaves are falsey; a found node is still a successful match.
            if found is not None and found is not False:
                return found
        except (ET.ParseError, sp.CalledProcessError):
            pass
        time.sleep(1)
    raise RuntimeError("UI condition not observed")
def tap(node):
    x1,y1,x2,y2 = map(int,re.findall(r"\d+",node.get("bounds","")))
    shell("input", "tap", str((x1+x2)//2),str((y1+y2)//2))
def by_id(suffix):
    return lambda n: next((x for x in n if x.get("resource-id") == FIXTURE+":id/"+suffix),None)
def by_text(text):
    return lambda n: next((x for x in n if x.get("text","")==text),None)
def current_vault():
    report = shell("dumpsys", "activity", "activities")
    return any(VAULT+"/" in line for line in report.splitlines()
               if "mResumedActivity:" in line or "topResumedActivity=" in line)
# Deliberately refuse to run outside a job-owned Android emulator.
if os.environ.get("CI") != "true":
    raise RuntimeError("CI only")
devices = [line.split()[0] for line in adb("devices").splitlines()[1:] if line.endswith("\tdevice")]
if len(devices) != 1 or not devices[0].startswith("emulator-") or shell("getprop","ro.kernel.qemu") != "1":
    raise RuntimeError("Refusing to run outside a fresh emulator")
previous = shell("settings","get","secure","autofill_service")
try:
    shell("settings","put","secure","autofill_service",PROVIDER)
    time.sleep(2)
    assert shell("settings","get","secure","autofill_service")==PROVIDER
    shell("am","force-stop",FIXTURE)
    shell("am","start","-W","-n",FIXTURE+"/.FixtureActivity")
    wait_for(by_text("FIXTURE_AUTOFILL_ENABLED"))
    tap(wait_for(by_id("fixture_username")))
    time.sleep(2) # Allow framework to deliver onFillRequest before entering values.
    shell("input","text","dummy-fixture-user")
    tap(wait_for(by_id("fixture_password")))
    shell("input","text","dummy-fixture-pass")
    shell("input","keyevent","KEYCODE_BACK")
    tap(wait_for(by_id("fixture_submit")))
    # Android UI can localize buttons; this CI emulator defaults to en-US.
    wait_for(lambda n: any("Flow Vault" in x.get("text","") for x in n) and
             any(x.get("text","").strip().lower()=="save" for x in n))
    print("SYSTEM_SAVE_PROMPT_OBSERVED")
    save = wait_for(lambda n: next((x for x in n if x.get("text","").strip().lower()=="save"),None))
    tap(save)
    end = time.monotonic()+15
    while time.monotonic() < end and not current_vault():
        time.sleep(1)
    if not current_vault():
        raise RuntimeError("Vault review activity was not observed")
    print("SYSTEM_SAVE_HANDOFF_OBSERVED")
    # This proves the real external form and OS consent handoff, not auth or vault persistence.
finally:
    if previous in ("null",""):
        shell("settings","delete","secure","autofill_service")
    else:
        shell("settings","put","secure","autofill_service",previous)
    shell("am","force-stop",FIXTURE)
    shell("am","force-stop",VAULT)
    shell("rm","-f","/sdcard/flow-vault-fixture-ui.xml")
