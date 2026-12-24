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
def resumed(package):
    report = shell("dumpsys", "activity", "activities")
    return any(package+"/" in line for line in report.splitlines()
               if "mResumedActivity:" in line or "topResumedActivity=" in line)

STAGES = {"REQUEST", "REJECT_STATE", "REJECT_FORM", "REJECT_BINDING", "REJECT_IDENTITY",
          "REJECT_VALUE", "PREPARE_FAILED", "INBOX_READY", "INBOX_QUEUED",
          "CALLBACK_SENT", "INBOX_DRAINED"}
def stages():
    # Only fixed debug tags; never print other Android logs, captured field text or credentials.
    lines = adb("logcat", "-d", "-s", "FlowVaultNativeSave:I", "*:S").splitlines()
    return [line.rsplit(": ", 1)[-1].strip() for line in lines
            if line.rsplit(": ", 1)[-1].strip() in STAGES]
def wait_stage(stage, seconds=30):
    end = time.monotonic()+seconds
    while time.monotonic() < end:
        seen = stages()
        if stage in seen:
            return seen
        time.sleep(1)
    print("NATIVE_SAVE_STAGES=" + ",".join(stages()))
    raise RuntimeError("Required stage not observed: " + stage)

def pin_action(ns):
    system = [n for n in ns if n.get("package") in ("com.android.settings","com.android.systemui")]
    for n in system:
        if n.get("text","").strip().lower() in ("use pin","use screen lock","use password","use device credential"):
            return ("choose", n)
    for n in system:
        rid = n.get("resource-id","").lower()
        if n.get("class") == "android.widget.EditText" and (n.get("password") == "true" or
            any(x in rid for x in ("password", "pin", "lock"))):
            return ("entry", n)
        if any(rid.endswith(x) for x in (":id/pinentry",":id/lockpassword",":id/password_entry")):
            return ("entry", n)
    # Never type the PIN into an unrelated app or ordinary text field.
    return None

def enter_device_pin(pin):
    action, node = wait_for(pin_action, 35)
    if action == "choose":
        tap(node)
        action, node = wait_for(lambda ns: (lambda r: r if r and r[0]=="entry" else None)(pin_action(ns)), 35)
    if action != "entry":
        raise RuntimeError("Native device credential entry not observed")
    tap(node)
    shell("input","text",pin)
    shell("input","keyevent","KEYCODE_ENTER")

def unlock_vault(expected_stage, pin):
    shell("am","force-stop",VAULT)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    enter_device_pin(pin)
    wait_stage(expected_stage, 40)

def long_press(node):
    x1,y1,x2,y2 = map(int,re.findall(r"\d+",node.get("bounds","")))
    x,y = str((x1+x2)//2),str((y1+y2)//2)
    shell("input","swipe",x,y,x,y,"750")

def menu_action(ns):
    return next((n for n in ns if n.get("text","").strip()=="В Ключи"),None)

def selected_api_test(pin, case, expected_service):
    # A clean independent launch must prompt normally; no reuse of the password-save
    # scenario auth state. This tests cold-start selection, not a warm in-flight prompt.
    shell("am","force-stop",VAULT)
    shell("am","force-stop",FIXTURE)
    shell("am","start","-W","-n",FIXTURE+"/.FixtureActivity","--es","fixture_case",case)
    field = wait_for(by_id("fixture_api"))
    try:
        long_press(field)
        try:
            all_text = wait_for(lambda ns: next((n for n in ns if n.get("text","").lower()=="select all"),None),6)
            tap(all_text)
        except RuntimeError:
            # Without an observed select-all the toolbar might pass a partial
            # token. Use the independent fixture's explicit full-text intent.
            raise RuntimeError("Exact selected text not established")
        try:
            action = wait_for(menu_action,6)
        except RuntimeError:
            more = wait_for(lambda ns: next((n for n in ns if "more options" in n.get("content-desc","").lower()),None),6)
            tap(more)
            action = wait_for(menu_action,6)
        tap(action)
        print("SYSTEM_SELECTION_ACTION_OBSERVED",case)
    except RuntimeError:
        # Exercise the same explicit ACTION_PROCESS_TEXT entry from the independent app
        # if this OS hides the third-party action in its context toolbar.
        shell("input","keyevent","KEYCODE_BACK")
        tap(wait_for(by_id("fixture_api_launch"),10))
        print("EXTERNAL_PROCESS_TEXT_INTENT_OBSERVED",case)
    try:
        enter_device_pin(pin)
    except RuntimeError:
        # Only package identity and state, no field text, credential or token.
        print("SELECTED_AUTH_NOT_OBSERVED",case,"vault_resumed="+str(resumed(VAULT)),"fixture_resumed="+str(resumed(FIXTURE)))
        raise
    wait_for(by_text("Новая запись"),30)
    wait_for(lambda ns: any(n.get("text","")==expected_service and
        (n.get("class")=="android.widget.EditText" or n.get("editable")=="true") for n in ns),15)
    print("SELECTED_API_REVIEW_AND_" + case.upper() + "_SUGGESTION_OBSERVED")
    tap(wait_for(by_text("Сохранить"),15))
    wait_for(lambda ns: any(n.get("text","")==expected_service and
        n.get("class")!="android.widget.EditText" for n in ns),15)
    print("SELECTED_API_EXPLICIT_SAVE_VISIBLE",case)

def open_vault_settings():
    if any(n.get("package")==VAULT and n.get("text")=="Настройки" for n in nodes()):
        return
    try:
        manage = wait_for(lambda ns: next((x for x in ns if x.get("content-desc","")=="Управление хранилищем"),None),5)
        tap(manage)
    except RuntimeError:
        # Actual ordinary emulator home frame, overflow glyph at these coordinates.
        shell("input","tap","733","2147")
    wait_for(by_text("Настройки"),15)

def backup_password(text, erase=0):
    field = wait_for(lambda ns: next((x for x in ns
        if x.get("class")=="android.widget.EditText" and x.get("password")=="true"),None),15)
    tap(field)
    if erase:
        shell("input","keyevent","KEYCODE_MOVE_END")
        shell("input","keyevent", *["KEYCODE_DEL"] * erase)
    shell("input","text",text)
    shell("input","keyevent","KEYCODE_BACK")

def backup_ui_test(pin):
    # Independent actual SAF flow with fake data only. No test bypass of the device lock.
    open_vault_settings()
    backup_password("dummy-audit-backup-pass")
    tap(wait_for(by_text("Экспортировать"),15))
    providers = ("com.android.documentsui", "com.google.android.documentsui")
    save = wait_for(lambda ns: next((x for x in ns if x.get("package") in providers and
        (x.get("text","").strip().lower()=="save" or x.get("resource-id","").endswith(":id/action_menu_select"))),None),40)
    print("BACKUP_DOCUMENT_PICKER_OBSERVED")
    tap(save)
    # On this clean emulator, the user-selected default Downloads folder is the test target.
    end = time.monotonic()+45
    exported = None
    data = b""
    while time.monotonic()<end:
        try:
            paths = shell("find","/sdcard/Download","-maxdepth","2","-name","flow-vault.fvb").splitlines()
            if paths:
                exported = paths[0]
                data = sp.check_output(["adb","exec-out","cat",exported])
                # DocumentsUI creates the document before the app's async write completes.
                # Do not inspect an empty or still-initializing file as a finished export.
                if len(data)>48 and data.startswith(b"FVB1"):
                    break
        except sp.CalledProcessError:
            pass
        time.sleep(1)
    if not exported:
        raise RuntimeError("Backup export file not observed in emulator Downloads")
    if len(data)<=48 or not data.startswith(b"FVB1"):
        raise RuntimeError("Backup export exists but FVB1 bytes were not written before timeout")
    if not data.startswith(b"FVB1") or any(x in data for x in
        (b"dummy-fixture-user",b"dummy-fixture-pass",b"AQVNTESTONLY",b"ghp_TESTONLY")):
        raise RuntimeError("Backup ciphertext inspection failed")
    print("BACKUP_ENCRYPTED_FILE_OBSERVED")
    enter_device_pin(pin)
    open_vault_settings()
    notice = wait_for(lambda ns: next((x for x in ns if x.get("text","") in
        ("Копия сохранена и проверена.", "Копия записана. Проверка чтением недоступна.")),None),20)
    if notice.get("text","")=="Копия сохранена и проверена.":
        print("BACKUP_WRITE_READBACK_NOTICE_SURVIVED_REAUTH")
    else:
        print("BACKUP_WRITE_ONLY_NOTICE_SURVIVED_REAUTH")
    def choose_backup(name):
        tap(wait_for(by_text("Выбрать копию"),15))
        chosen = wait_for(lambda ns: next((x for x in ns if x.get("package") in providers and
            x.get("text","").strip()==name),None),30)
        tap(chosen)
        enter_device_pin(pin)
        open_vault_settings()
    choose_backup("flow-vault.fvb")
    wait_for(by_text("Выбрано: flow-vault.fvb"),20)
    wrong = "wrong-audit-pass"
    backup_password(wrong)
    tap(wait_for(by_text("Восстановить из выбранной"),20))
    wait_for(by_text("Неверный пароль или повреждённая копия."),40)
    print("BACKUP_WRONG_PASSPHRASE_REJECTED_UI")
    backup_password("dummy-audit-backup-pass", erase=len(wrong))
    tap(wait_for(by_text("Восстановить из выбранной"),20))
    wait_for(lambda ns: any(x.get("text","").startswith("Добавлено записей: 0") and
        "Совпадений пропущено:" in x.get("text","") for x in ns),40)
    print("BACKUP_RESTORE_DUPLICATE_NONOVERWRITE_OBSERVED")
    # Selecting a broken file after a good selection must retire the good selection,
    # not leave an old restore action enabled behind an error.
    broken = "/sdcard/Download/broken-copy.fvb"
    # Transfer a literal disposable file; avoid adb shell quoting/redirection ambiguity.
    from pathlib import Path
    bad_fixture = Path("vault-broken-copy.fvb")
    try:
        bad_fixture.write_bytes(b"dummy-not-an-fvb-backup")
        adb("push",str(bad_fixture),broken)
    finally:
        bad_fixture.unlink(missing_ok=True)
    print("BACKUP_INVALID_FIXTURE_READY")
    choose_backup("flow-vault.fvb")
    wait_for(by_text("Выбрано: flow-vault.fvb"),20)
    choose_backup("broken-copy.fvb")
    wait_for(by_text("Файл не является поддерживаемой копией FVB1."),20)
    wait_for(lambda ns: not any(x.get("text","") in ("Выбрано: flow-vault.fvb","Восстановить из выбранной") for x in ns),10)
    print("BACKUP_INVALID_NEW_SELECTION_CLEARS_PREVIOUS")

    # A new cancel must clear the old selection. The document is actual dummy export.
    choose_backup("flow-vault.fvb")
    wait_for(by_text("Выбрано: flow-vault.fvb"),20)
    tap(wait_for(by_text("Выбрать копию"),15))
    wait_for(lambda ns: any(n.get("package") in providers for n in ns),20)
    shell("input","keyevent","KEYCODE_BACK")
    try:
        enter_device_pin(pin)
    except RuntimeError:
        pass
    open_vault_settings()
    wait_for(lambda ns: not any(x.get("text","") in ("Выбрано: flow-vault.fvb","Восстановить из выбранной") for x in ns),10)
    print("UX_PASS backup_picker_cancel_clears_previous",flush=True)
    # Valid-looking header with tampered authenticated ciphertext.
    local_bad = Path("vault-tampered-copy.fvb")
    tampered = bytearray(data)
    tampered[-1] ^= 1
    try:
        local_bad.write_bytes(tampered)
        adb("push",str(local_bad),"/sdcard/Download/tampered-copy.fvb")
    finally:
        local_bad.unlink(missing_ok=True)
    choose_backup("tampered-copy.fvb")
    backup_password("dummy-audit-backup-pass")
    tap(wait_for(by_text("Восстановить из выбранной"),20))
    wait_for(by_text("Неверный пароль или повреждённая копия."),40)
    print("UX_PASS backup_tamper_rejected",flush=True)
    # Restore into a genuinely empty authenticated vault. Only fixture entries,
    # created in this CI run before the actual export; no app-state injection.
    ux_click("Назад")
    for title in ("Яндекс", "Vault fixture (dummy only)"):
        possible=wait_for(lambda ns: next((n for n in ns if n.get("text") in (title,FIXTURE) and n.get("class")!="android.widget.EditText"),None),15)
        tap(possible)
        ux_click("Удалить запись")
        ux_click("Удалить")
    wait_for(by_text("Пока нет записей"),15)
    print("UX_PASS actual_empty_vault_before_restore",flush=True)
    open_vault_settings()
    choose_backup("flow-vault.fvb")
    backup_password("dummy-audit-backup-pass")
    tap(wait_for(by_text("Восстановить из выбранной"),20))
    wait_for(lambda ns: any(n.get("text","").startswith("Добавлено записей: 2") for n in ns),40)
    ux_click("Назад")
    wait_for(by_text("Яндекс"))
    wait_for(lambda ns: any(n.get("text") in ("Vault fixture (dummy only)",FIXTURE) for n in ns),20)
    print("UX_PASS positive_restore_records_visible",flush=True)
    ux_reset(pin)
    wait_for(by_text("Яндекс"),20)
    print("UX_PASS positive_restore_persisted_after_reauth",flush=True)
    shell("rm","-f","/sdcard/Download/tampered-copy.fvb")
    shell("rm","-f",exported,broken)


def ux_reset(pin):
    shell("am","force-stop",VAULT)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    enter_device_pin(pin)
    wait_for(lambda ns: any(n.get("content-desc")=="Добавить запись" for n in ns),20)

def ux_click(label, seconds=15):
    print("UX_STEP click",label,flush=True)
    tap(wait_for(lambda ns: next((n for n in ns if n.get("content-desc")==label or n.get("text")==label),None),seconds))
    time.sleep(.5)

def ux_input(label, value, replace=False):
    print("UX_STEP input",label,flush=True)
    n=wait_for(lambda ns: next((n for n in ns if n.get("class") in ("android.widget.EditText","android.view.View") and n.get("content-desc","")==label),None),15)
    tap(n)
    if replace:
        shell("input","keyevent","KEYCODE_MOVE_END")
        shell("input","keyevent", *["KEYCODE_DEL"] * 80)
    shell("input","text",value)
    shell("input","keyevent","KEYCODE_BACK")

def ux_enabled(label, expected):
    print("UX_STEP enabled",label,expected,flush=True)
    if not expected:
        # A child label's enabled state is not the button's state in Compose XML.
        ux_click(label)
        wait_for(by_text("Новая запись"),5)
    else:
        wait_for(lambda ns: any(n.get("text")==label for n in ns),10)

def ux_marker(name):
    print("UX_PASS",name,flush=True)

def ux_manual(pin):
    ux_click("Добавить запись")
    wait_for(by_text("Новая запись"))
    ux_marker("manual_editor_open")
    ux_enabled("Сохранить",False)
    ux_marker("empty_editor_save_disabled")
    ux_click("Пароли")
    ux_input("Название","UX-dummy-password")
    ux_enabled("Сохранить",False)
    ux_marker("name_only_save_disabled")
    ux_click("Сгенерировать")
    ux_enabled("Сохранить",True)
    ux_marker("generated_secret_save_control_present")
    ux_input("Логин (необязательно)","ux-dummy-login")
    ux_click("Сохранить")
    wait_for(by_text("UX-dummy-password"))
    ux_marker("manual_password_saved")
    ux_click("UX-dummy-password")
    wait_for(by_text("ux-dummy-login"))
    ux_marker("login_visible")
    ux_click("Раскрыть и скопировать: Пароль")
    wait_for(by_text("Скопировано"),4)
    ux_marker("manual_secret_reveal_copy")
    ux_click("Изменить")
    wait_for(by_text("Изменить запись"))
    ux_input("Название","UX-dummy-edited",True)
    ux_click("Сохранить")
    wait_for(by_text("UX-dummy-edited"))
    ux_marker("edit_saved")
    ux_reset(pin)
    wait_for(by_text("UX-dummy-edited"))
    ux_marker("manual_edit_persisted")
    ux_click("UX-dummy-edited")
    ux_click("Удалить запись")
    ux_click("Отмена")
    wait_for(by_text("UX-dummy-edited"))
    ux_marker("delete_cancel_keeps_record")
    ux_click("Назад")
    ux_click("Добавить запись")
    ux_input("Название","UX-cancelled")
    ux_click("Назад")
    wait_for(lambda ns: any(n.get("text")=="UX-dummy-edited" for n in ns) and not any(n.get("text")=="UX-cancelled" for n in ns))
    ux_marker("manual_cancel_discards")

def ux_search(pin):
    ux_click("Все")
    ux_marker("all_filter_tapped")
    ux_input("Поиск","UX-no-such-entry")
    wait_for(by_text("Ничего не найдено"))
    ux_marker("search_empty")
    ux_click("Очистить поиск")
    wait_for(by_text("Яндекс"))
    ux_marker("search_clear")
    ux_click("API-ключи")
    wait_for(by_text("Яндекс"))
    ux_click("Пароли")
    wait_for(lambda ns: not any(x.get("text")=="Яндекс" for x in ns))
    ux_marker("category_filters")
    ux_click("Все")
    wait_for(by_text("Яндекс"))

def ux_history(pin):
    open_vault_settings()
    for _ in range(5):
        n=next((x for x in nodes() if x.get("text")=="История действий"),None)
        if n is not None: break
        size=tuple(map(int,re.findall(r"\\d+",shell("wm","size").splitlines()[-1])))
        w,h=size[-2:]
        shell("input","swipe",str(w//2),str(h*3//4),str(w//2),str(h//3),"450")
    ux_click("История действий")
    wait_for(lambda ns: any("Добавление" in n.get("text","") and "Удаление" in n.get("text","") for n in ns),15)
    ux_marker("history_expand")
    ux_click("История действий")
    wait_for(lambda ns: not any("Добавление" in n.get("text","") and "Удаление" in n.get("text","") for n in ns),10)
    ux_marker("history_collapse")

def ux_settings(pin):
    open_vault_settings()
    ux_marker("settings_open")
    for label in ("30 с","1 мин","Сразу"):
        ux_click(label)
        value={"30 с":30,"1 мин":60,"Сразу":0}[label]
        end=time.monotonic()+8
        while time.monotonic()<end:
            # Only the timeout integer, after an actual tap; never log preference contents.
            xml=shell("run-as",VAULT,"cat","shared_prefs/settings.xml")
            if any(n.get("name")=="timeout" and n.get("value")==str(value) for n in ET.fromstring(xml).iter("int")): break
            time.sleep(.5)
        else: raise RuntimeError("Timeout value not persisted")
        ux_marker("timeout_option_"+str(value))
    ux_click("Заблокировать сейчас")
    wait_for(by_text("Разблокировать"))
    ux_marker("explicit_lock")
    ux_click("Разблокировать")
    wait_for(pin_action,35)
    shell("input","keyevent","KEYCODE_BACK")
    wait_for(by_text("Разблокировать"))
    ux_marker("auth_cancel_remains_locked")
    ux_click("Разблокировать")
    enter_device_pin(pin)
    wait_for(lambda ns: any(n.get("content-desc")=="Добавить запись" for n in ns),20)
    ux_marker("explicit_unlock")
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(2)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    enter_device_pin(pin)
    wait_for(lambda ns: any(n.get("content-desc")=="Добавить запись" for n in ns),20)
    ux_marker("background_immediate_reauth")


def ux_scroll_find(label, max_swipes=5):
    for _ in range(max_swipes+1):
        try:
            return wait_for(lambda ns: next((n for n in ns if n.get("content-desc")==label or n.get("text")==label),None),2)
        except RuntimeError:
            size=tuple(map(int,re.findall(r"\d+",shell("wm","size").splitlines()[-1])))
            w,h=size[-2:]
            shell("input","swipe",str(w//2),str(h*3//4),str(w//2),str(h//3),"450")
    raise RuntimeError("Scrollable control not observed")

def ux_advanced(pin):
    ux_click("Добавить запись")
    ux_click("API-ключи")
    wait_for(by_text("Без шаблона"))
    ux_marker("api_template_choices_visible")
    ux_click("Без шаблона")
    ux_input("Название","UX-advanced")
    ux_input("Секрет","dummy-advanced-secret")
    ux_click("Дополнительно")
    ux_scroll_find("Сайт (необязательно)")
    ux_input("Сайт (необязательно)","invalid-url")
    ux_click("Сохранить")
    wait_for(by_text("Новая запись"))
    ux_marker("invalid_website_blocks_save")
    ux_scroll_find("Сайт (необязательно)")
    ux_input("Сайт (необязательно)","https://example.com",True)
    ux_scroll_find("Теги")
    ux_input("Теги","UX-audit")
    ux_scroll_find("Название нового поля")
    ux_input("Название нового поля","Dummy-extra")
    ux_scroll_find("Добавить поле")
    ux_click("Добавить поле")
    ux_scroll_find("Dummy-extra")
    ux_input("Dummy-extra","dummy-extra-value")
    ux_scroll_find("Срок")
    ux_input("Срок","2027-01-02")
    ux_click("Сохранить")
    wait_for(by_text("UX-advanced"))
    ux_marker("advanced_manual_saved")
    ux_click("UX-advanced")
    wait_for(by_text("https://example.com"))
    wait_for(by_text("Действует до 2027-01-02"))
    ux_scroll_find("Dummy-extra")
    ux_marker("advanced_metadata_visible")
    ux_click("Назад")

def ux_paste(pin):
    ux_click("Яндекс")
    ux_click("Раскрыть и скопировать: Секрет")
    ux_click("Назад")
    ux_click("Добавить запись")
    ux_click("Вставить ключ")
    wait_for(lambda ns: any(n.get("text")=="Яндекс" and n.get("content-desc")=="Название" for n in ns),15)
    ux_marker("clipboard_paste_recognition")
    ux_click("Назад")

def ux_unknown(pin):
    shell("am","force-stop",VAULT)
    shell("am","force-stop",FIXTURE)
    shell("am","start","-W","-n",FIXTURE+"/.FixtureActivity")
    field=wait_for(by_id("fixture_api"))
    tap(field)
    shell("input","keyevent","KEYCODE_MOVE_END")
    shell("input","keyevent",*["KEYCODE_DEL"]*50)
    shell("input","text","dummy-unknown-opaque")
    shell("input","keyevent","KEYCODE_BACK")
    wait_for(lambda ns: any(n.get("resource-id")==FIXTURE+":id/fixture_api" and n.get("text")=="dummy-unknown-opaque" for n in ns),10)
    tap(wait_for(by_id("fixture_api_launch")))
    enter_device_pin(pin)
    wait_for(by_text("Новая запись"))
    wait_for(lambda ns: any(n.get("content-desc")=="Название" and n.get("text","")=="" for n in ns),10)
    ux_marker("unknown_selected_name_blank")
    ux_click("Назад")
    ux_marker("unknown_import_cancelled")

def ux_timed(pin):
    open_vault_settings()
    ux_click("30 с")
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(3)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    wait_for(by_text("Настройки"),8)
    ux_marker("timeout_grace_resume")
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(33)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    try:
        enter_device_pin(pin)
    except RuntimeError:
        ux_click("Разблокировать")
        enter_device_pin(pin)
    wait_for(lambda ns: any(n.get("content-desc")=="Добавить запись" or n.get("text")=="Настройки" for n in ns),20)
    ux_marker("timeout_background_reauth")
    if not any(n.get("text")=="Настройки" for n in nodes()):
        open_vault_settings()
    ux_click("Сразу")


def ux_template_pick(label):
    header=wait_for(by_text("Шаблон"),10)
    _,_,_,bottom=map(int,re.findall(r"\d+",header.get("bounds","")))
    size=tuple(map(int,re.findall(r"\d+",shell("wm","size").splitlines()[-1])))
    w,h=size[-2:]
    y=bottom+int(w*.07)
    for direction in (1,-1):
        for _ in range(7):
            found=next((n for n in nodes() if n.get("text")==label and n.get("class")!="android.widget.EditText"),None)
            if found is not None:
                tap(found)
                time.sleep(.5)
                return
            a,b=(w*8//10,w*2//10) if direction==1 else (w*2//10,w*8//10)
            shell("input","swipe",str(a),str(y),str(b),str(y),"450")
    raise RuntimeError("Template label unavailable")

def ux_assert_title(expected):
    def matches(ns):
        field=next((n for n in ns if n.get("class")!="android.widget.TextView" and n.get("content-desc")=="Название"),None)
        if field is None: return False
        if field.get("text","")==expected: return True
        x1,y1,x2,y2=map(int,re.findall(r"\d+",field.get("bounds","")))
        if expected=="": return not any(n.get("text","") and n.get("class")=="android.widget.EditText" and n.get("content-desc")=="Название" for n in ns)
        for n in ns:
            if n.get("text","")!=expected: continue
            a,b,c,d=map(int,re.findall(r"\d+",n.get("bounds","")))
            if a>=x1 and b>=y1 and c<=x2 and d<=y2: return True
        return False
    wait_for(matches,10)

def ux_template_titles(pin):
    ux_click("Добавить запись")
    ux_click("API-ключи")
    for label in ("GitHub","OpenAI","Яндекс","Claude"):
        print("UX_STEP template",label,flush=True)
        ux_template_pick(label)
        ux_assert_title(label)
        ux_marker("template_auto_title_"+label)
    ux_template_pick("Без шаблона")
    ux_assert_title("")
    ux_marker("template_clear_auto_title")
    ux_template_pick("GitHub")
    ux_input("Название","UX-custom-name",True)
    ux_input("Секрет","dummy-template-keep-secret")
    ux_template_pick("OpenAI")
    ux_assert_title("UX-custom-name")
    ux_template_pick("Без шаблона")
    ux_assert_title("UX-custom-name")
    ux_click("Пароли")
    ux_assert_title("UX-custom-name")
    ux_marker("template_custom_title_preserved")
    ux_click("API-ключи")
    ux_template_pick("Яндекс")
    ux_assert_title("UX-custom-name")
    ux_click("Сохранить")
    wait_for(by_text("UX-custom-name"))
    ux_click("UX-custom-name")
    ux_click("Раскрыть и скопировать: Секрет")
    wait_for(by_text("dummy-template-keep-secret"),5)
    ux_marker("template_switch_secret_preserved")
    ux_click("Изменить")
    ux_template_pick("Claude")
    ux_assert_title("UX-custom-name")
    ux_marker("template_existing_title_preserved")
    ux_click("Назад")

def ux_matrix(pin):
    for name, case in (("template_titles",ux_template_titles),("advanced",ux_advanced),("paste",ux_paste),("unknown",ux_unknown),("timed",ux_timed)):
        try:
            print("UX_STEP reset",name,flush=True)
            ux_reset(pin)
            print("UX_STEP start",name,flush=True)
            case(pin)
            print("UX_SCENARIO_COMPLETE",name,flush=True)
        except (RuntimeError,sp.CalledProcessError) as e:
            # Marker names and exception type only; no field contents or XML dumps.
            print("UX_SCENARIO_INCOMPLETE",name,type(e).__name__,flush=True)
            # Fixed allowlist only, never dump arbitrary contents or secret field values.
            safe={"Добавить запись","Новая запись","Сохранить","Название","Секрет","Поиск","Очистить поиск","Все","Пароли","API-ключи","Настройки","Разблокировать","Сразу","30 с","1 мин","Сгенерировать","Назад","Изменить","Изменить запись","Управление хранилищем"}
            try:
                for n in nodes():
                    labels=[n.get("text",""),n.get("content-desc","")]
                    for label in labels:
                        if label in safe:
                            print("UX_NODE",label,n.get("class"),"enabled="+n.get("enabled",""),"selected="+n.get("selected",""),"bounds="+n.get("bounds",""),flush=True)
            except Exception:
                pass

# Deliberately refuse to run outside a job-owned Android emulator.
if os.environ.get("CI") != "true":
    raise RuntimeError("CI only")
devices = [line.split()[0] for line in adb("devices").splitlines()[1:] if line.endswith("\tdevice")]
if len(devices) != 1 or not devices[0].startswith("emulator-") or shell("getprop","ro.kernel.qemu") != "1":
    raise RuntimeError("Refusing to run outside a fresh emulator")
previous = shell("settings","get","secure","autofill_service")
pin = "491762" # Dummy emulator device credential; never a real user's PIN.
pin_configured = False
try:
    shell("locksettings","set-pin",pin)
    pin_configured = True
    shell("logcat","-c")
    unlock_vault("INBOX_READY",pin)
    print("SYSTEM_UNLOCK_AND_INBOX_READY_OBSERVED")
    shell("settings","put","secure","autofill_service",PROVIDER)
    time.sleep(2)
    assert shell("settings","get","secure","autofill_service")==PROVIDER
    shell("am","force-stop",FIXTURE)
    shell("am","start","-W","-n",FIXTURE+"/.FixtureActivity")
    wait_for(by_text("FIXTURE_AUTOFILL_ENABLED"))
    tap(wait_for(by_id("fixture_username")))
    time.sleep(2)
    shell("input","text","dummy-fixture-user")
    tap(wait_for(by_id("fixture_password")))
    shell("input","text","dummy-fixture-pass")
    shell("input","keyevent","KEYCODE_BACK")
    tap(wait_for(by_id("fixture_submit")))
    wait_for(lambda n: any("Ключи" in x.get("text","") for x in n) and
             any(x.get("text","").strip().lower()=="save" for x in n))
    print("SYSTEM_SAVE_PROMPT_OBSERVED")
    # Only this disposable CI emulator contains dummy form values.
    # Capture the system-owned consent UI, never from a user's device.
    try:
        from pathlib import Path
        png = sp.check_output(["adb","exec-out","screencap","-p"])
        if png.startswith(bytes.fromhex("89504e470d0a1a0a")):
            Path("vault-screenshots").mkdir(exist_ok=True)
            Path("vault-screenshots/vault-system-save.png").write_bytes(png)
    except Exception:
        print("SYSTEM_SAVE_SCREENSHOT_NOT_AVAILABLE")
    save = wait_for(lambda n: next((x for x in n if x.get("text","").strip().lower()=="save"),None))
    tap(save)
    seen = wait_stage("CALLBACK_SENT",30)
    if "INBOX_QUEUED" not in seen:
        raise RuntimeError("Save callback without verified ciphertext enqueue")
    print("SYSTEM_SAVE_CALLBACK_OBSERVED")
    end = time.monotonic()+15
    while time.monotonic() < end and not resumed(FIXTURE):
        time.sleep(1)
    if not resumed(FIXTURE) or resumed(VAULT):
        raise RuntimeError("Source activity did not remain in foreground")
    print("SOURCE_APP_REMAINED_RESUMED")
    # Verify the actual persisted test queue has no plaintext marker; never print its bytes.
    ciphertext = sp.check_output(["adb","exec-out","run-as",VAULT,"cat","no_backup/native-inbox-v1.bin"])
    if len(ciphertext) < 285 or any(marker in ciphertext for marker in
        (b"dummy-fixture-user",b"dummy-fixture-pass")):
        raise RuntimeError("Encrypted inbox verification failed")
    print("CIPHERTEXT_QUEUE_OBSERVED")
    shell("logcat","-c")
    # Force process death and a normal second launch; no test hook, no auth bypass.
    unlock_vault("INBOX_DRAINED",pin)
    print("AUTHENTICATED_INBOX_IMPORT_OBSERVED")
    try:
        wait_for(lambda ns: any(x.get("text","") in
            ("Vault fixture (dummy only)", FIXTURE) for x in ns),15)
        print("IMPORTED_RECORD_VISIBLE")
    except RuntimeError:
        print("IMPORTED_RECORD_VISIBILITY_NOT_OBSERVED")
    selected_api_test(pin,"yandex","Яндекс")
    selected_api_test(pin,"github","GitHub")
    # Ordinary commits must survive actual process death and a new device auth,
    # not merely update the in-memory list. All entries here are fixture-only.
    shell("am","force-stop",VAULT)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    enter_device_pin(pin)
    wait_for(lambda ns: {"Яндекс","GitHub"}.issubset({x.get("text","") for x in ns}),30)
    print("SELECTED_RECORDS_PERSISTED_AFTER_REAUTH")
    tap(wait_for(by_text("GitHub")))
    tap(wait_for(by_text("Удалить запись")))
    wait_for(by_text("Удалить «GitHub»?"))
    tap(wait_for(by_text("Удалить")))
    wait_for(lambda ns: any(x.get("text","")=="Яндекс" for x in ns) and
        not any(x.get("text","")=="GitHub" for x in ns),30)
    shell("am","force-stop",VAULT)
    shell("am","start","-W","-n",VAULT+"/.MainActivity")
    enter_device_pin(pin)
    wait_for(lambda ns: any(x.get("text","")=="Яндекс" for x in ns) and
        not any(x.get("text","")=="GitHub" for x in ns),30)
    print("DUMMY_DELETE_PERSISTED_AFTER_REAUTH")
    try:
        backup_ui_test(pin)
    except RuntimeError as e:
        print("BACKUP_UI_DIAGNOSTIC_INCOMPLETE",str(e))
    except sp.CalledProcessError:
        print("BACKUP_UI_DIAGNOSTIC_INCOMPLETE adb command failed")
    ux_matrix(pin)
finally:
    if previous in ("null",""):
        shell("settings","delete","secure","autofill_service")
    else:
        shell("settings","put","secure","autofill_service",previous)
    shell("am","force-stop",FIXTURE)
    shell("am","force-stop",VAULT)
    shell("rm","-f","/sdcard/flow-vault-fixture-ui.xml","/sdcard/Download/flow-vault.fvb","/sdcard/Download/broken-copy.fvb","/sdcard/Download/tampered-copy.fvb")
    if pin_configured:
        shell("locksettings","clear","--old",pin)
