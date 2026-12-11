from pathlib import Path
import shutil
root=Path(__file__).parent
dst=root/"app/src/main/python"
dst.mkdir(parents=True,exist_ok=True)
shutil.copytree(root.parent/"sales-flow-rc2/sf",dst/"sf",dirs_exist_ok=True)
shutil.copy2(root/"native_entry.py",dst/"native_entry.py")
def patch(name,pairs):
    p=dst/"sf"/name
    s=p.read_text()
    for old,new in pairs:
        assert s.count(old)==1,(name,old)
        s=s.replace(old,new,1)
    p.write_text(s)
patch("app.py",[
    ('port: int = WEB_PORT','port: int = 47822'),
    ('loop.add_signal_handler(sig, ctx.request_quit)','pass  # Android worker thread'),
])
patch("config.py",[
    ('    def web_token(self) -> str:', '''    def clear_tg_api(self) -> None:
        data = dict(self.data)
        data.pop("tg_api_id", None)
        data.pop("tg_api_hash", None)
        _atomic_write(self.path, json.dumps(data), 0o600)
        self.data = data

    def set_tg_api(self, api_id: int, api_hash: str) -> None:
        data = dict(self.data, tg_api_id=str(api_id), tg_api_hash=api_hash)
        _atomic_write(self.path, json.dumps(data), 0o600)
        self.data = data

    def web_token(self) -> str:'''),
])
patch("web.py",[
    ('        api_hash = str(d.get("api_hash", "")).strip().lower()', '        if not 1 <= api_id <= 2147483647:\n            raise ValueError("API ID — положительное целое число")\n        api_hash = str(d.get("api_hash", "")).strip().lower()'),
    ('        ctx.secrets.set("tg_api_id", str(api_id))\n        ctx.secrets.set("tg_api_hash", api_hash)', '        ctx.secrets.set_tg_api(api_id, api_hash)'),
])
patch("respond.py",[
    ('        import aiohttp  # imported lazily: tests and rules-only mode do not need it', '''        import aiohttp  # imported lazily: tests and rules-only mode do not need it
        from urllib.parse import urlsplit
        endpoint = urlsplit(self.base_url)
        if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
            raise ValueError("ИИ-провайдер: требуется HTTPS URL без логина, пароля и параметров")'''),
    ('json=body, headers=headers) as r:', 'json=body, headers=headers, allow_redirects=False) as r:'),
    ('                r.raise_for_status()', '                if 300 <= r.status < 400:\n                    raise ValueError("Редирект ИИ-провайдера запрещён")\n                r.raise_for_status()'),
])
patch("botapi.py",[
    ('timeout=aiohttp.ClientTimeout(total=timeout)) as r:', 'timeout=aiohttp.ClientTimeout(total=timeout), allow_redirects=False) as r:'),
    ('''        for key in ("message", "my_chat_member"):
            chat = (u.get(key) or {}).get("chat")
            if chat and chat.get("type") in ("group", "supergroup", "channel"):
                self.chats[chat["id"]] = {"id": chat["id"], "title": chat.get("title", ""), "type": chat["type"]}
        msg = u.get("message")
        if msg and (msg.get("text") or "").startswith("/start") and msg["chat"]["type"] != "private":''','''        msg = u.get("message") or {}
        chat = msg.get("chat") or {}
        owner = self.get_owner_id()
        command = (msg.get("text") or "").strip().split()
        accepted = {"/start"}
        if self.username:
            accepted.add("/start@" + self.username.lower())
        if (owner and (msg.get("from") or {}).get("id") == owner
                and not msg.get("sender_chat")
                and chat.get("type") in ("group", "supergroup")
                and command and command[0].lower() in accepted):
            self.chats[chat["id"]] = {"id": chat["id"], "title": chat.get("title", ""), "type": chat["type"]}'''),
])
patch("tgclient.py",[
    ('device_model="Mac mini", system_version="macOS"','device_model="Android", system_version="Android"'),
    ('scale=6, border=2,','scale=6, border=4,'),
])
patch("__init__.py",[('0.6.0-rc2','0.6.0-rc2-android-native-preview.4')])
patch("static/app.js",[
    ('["need_login", "qr_wait", "need_password", "no_api"]','["need_login", "qr_wait", "need_password", "no_api", "phone_request", "phone_wait", "phone_check", "qr_request", "resetting_api"]'),
    ('Они хранятся только на этом Mac.','Они хранятся только на этом телефоне.'),
    ('h("input", { type: "text", id: "api-id",', 'h("a", {href:"https://my.telegram.org",rel:"noreferrer"}, "Открыть my.telegram.org"), h("input", { type: "text", id: "api-id",'),
    ('try { S = await api("/api/state"); } catch (e) { return; }','let next; try { next = await api("/api/state"); } catch (e) { if(!S) root.replaceChildren(h("p",{class:"err"},"Нет связи с Sales Flow. Повторяем подключение…")); return; } if(seq!==refreshSeq || (pendingAction && !force))return; S=next;'),
    ('Токен хранится только на этом Mac.','Токен хранится только на этом телефоне.'),
    ('let S = null, view = "home", lastKey = "", cache = {};','let S = null, view = "home", lastKey = "", cache = {}; let pendingAction = false, refreshSeq = 0, restarting=false;'),
    ('async function act(fn) { try { await fn(); await refresh(true); } catch (e) { toast(e.message, true); } }','async function act(fn) { if(pendingAction)return; pendingAction=true; try { await fn(); await refresh(true); } catch(e) { toast(e.message,true); } finally { pendingAction=false; } }'),
    ('async function refresh(force) {','async function refresh(force) { if(restarting || (pendingAction && !force))return; const seq=++refreshSeq;'),
    ('const busy = root.contains(document.activeElement)', 'if(seq!==refreshSeq || (pendingAction && !force))return; const busy = root.contains(document.activeElement)'),
    ('setInterval(() => document.hidden || refresh(), 2500);','setInterval(() => document.hidden || refresh(), 2500); document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();});'),
    ('id: "api-id", placeholder:', 'id: "api-id", inputmode:"numeric", placeholder:'),
    ('h("button", { class: "btn primary", onclick: () => act(() => api("/api/telegram/login", "POST")) }, "Войти в Telegram"));','''h("input", {type:"tel",id:"tg-phone",placeholder:"+79991234567",autocomplete:"tel"}),
    h("button",{class:"btn primary",onclick:()=>act(()=>api("/api/android/phone","POST",{phone:el("tg-phone").value}))},"Получить код"),
    h("button",{class:"btn",onclick:()=>act(()=>api("/api/telegram/login","POST"))},"Вход по QR (другой экран)"));
  if(t.state==="phone_wait")return h("div",{class:"stack"},t.error&&h("p",{class:"err small"},t.error),h("input",{id:"tg-code",type:"text",inputmode:"numeric",autocomplete:"one-time-code",placeholder:"Код Telegram"}),h("button",{class:"btn primary",onclick:()=>act(()=>api("/api/android/code","POST",{code:el("tg-code").value}))},"Подтвердить"));
  if(["phone_request","phone_check","qr_request"].includes(t.state))return h("p",{},"Ожидаем Telegram…");'''),
    ('function telegramLogin() {', '''async function resetApiKeys() {
  if(pendingAction || !(await ask("Сбросить API ID и API Hash? Настройки и данные бота останутся. После сброса нужно снова открыть Sales Flow.", "Сбросить")))return;
  pendingAction=true;
  try {
    await api("/api/android/reset-api","POST",{confirm:true});
    restarting=true;
    root.replaceChildren(h("div",{class:"card stack"},h("h2",{},"Ключи сброшены"),h("p",{},"Закройте и снова откройте Sales Flow, затем введите правильные ключи.")));
  } catch(e){toast(e.message,true);} finally{pendingAction=false;}
}
function telegramLogin() {'''),
    ('h("button",{class:"btn",onclick:()=>act(()=>api("/api/telegram/login","POST"))},"Вход по QR (другой экран)"));', 'h("button",{class:"btn",onclick:()=>act(()=>api("/api/telegram/login","POST"))},"Вход по QR (другой экран)"),h("button",{class:"btn quiet",onclick:resetApiKeys},"Исправить API-ключи"));'),
    ('Напишите в нужной группе команду /start — она появится здесь.', 'После входа в Telegram отправьте /start в нужной группе лично, не анонимно — она появится здесь.'),
    ('На телефоне: Telegram → Настройки → Устройства → Подключить устройство, и наведите камеру.', 'QR требует второго экрана. Для входа только на этом телефоне используйте номер телефона.'),
    ('Запускать при входе в macOS','Автозапуск Android недоступен'),
    ('autostart: c("auto-start")','autostart: false'),
    ('h("div", { class: "card" }, chk("auto-start", "Автозапуск Android недоступен", s.autostart)),','h("p", {class:"muted small"}, "Фоновая работа зависит от Android."),'),
])
with (dst/"sf/static/app.css").open("a") as f:
    f.write("\n@media(max-width:520px){.top{flex-direction:column;align-items:stretch}.nav button{flex:1;padding:12px 4px;min-width:0}.btn{min-height:44px}.row{flex-wrap:wrap}.qr{max-width:100%;height:auto}.seg button{min-height:44px}input,textarea,select{font-size:16px!important}}\n")
