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
patch("tgclient.py",[
    ('device_model="Mac mini", system_version="macOS"','device_model="Android", system_version="Android"'),
    ('scale=6, border=2,','scale=6, border=4,'),
])
patch("__init__.py",[('0.6.0-rc2','0.6.0-rc2-android-native-preview.3')])
patch("static/app.js",[
    ('["need_login", "qr_wait", "need_password", "no_api"]','["need_login", "qr_wait", "need_password", "no_api", "phone_request", "phone_wait", "phone_check", "qr_request"]'),
    ('Они хранятся только на этом Mac.','Они хранятся только на этом телефоне.'),
    ('h("input", { type: "text", id: "api-id",', 'h("a", {href:"https://my.telegram.org",rel:"noreferrer"}, "Открыть my.telegram.org"), h("input", { type: "text", id: "api-id",'),
    ('try { S = await api("/api/state"); } catch (e) { return; }','let next; try { next = await api("/api/state"); } catch (e) { if(!S) root.replaceChildren(h("p",{class:"err"},"Нет связи с Sales Flow. Повторяем подключение…")); return; } if(seq!==refreshSeq || (pendingAction && !force))return; S=next;'),
    ('Токен хранится только на этом Mac.','Токен хранится только на этом телефоне.'),
    ('let S = null, view = "home", lastKey = "", cache = {};','let S = null, view = "home", lastKey = "", cache = {}; let pendingAction = false, refreshSeq = 0;'),
    ('async function act(fn) { try { await fn(); await refresh(true); } catch (e) { toast(e.message, true); } }','async function act(fn) { if(pendingAction)return; pendingAction=true; try { await fn(); await refresh(true); } catch(e) { toast(e.message,true); } finally { pendingAction=false; } }'),
    ('async function refresh(force) {','async function refresh(force) { if(pendingAction && !force)return; const seq=++refreshSeq;'),
    ('const busy = root.contains(document.activeElement)', 'if(seq!==refreshSeq || (pendingAction && !force))return; const busy = root.contains(document.activeElement)'),
    ('setInterval(() => document.hidden || refresh(), 2500);','setInterval(() => document.hidden || refresh(), 2500); document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();});'),
    ('id: "api-id", placeholder:', 'id: "api-id", inputmode:"numeric", placeholder:'),
    ('h("button", { class: "btn primary", onclick: () => act(() => api("/api/telegram/login", "POST")) }, "Войти в Telegram"));','''h("input", {type:"tel",id:"tg-phone",placeholder:"+79991234567",autocomplete:"tel"}),
    h("button",{class:"btn primary",onclick:()=>act(()=>api("/api/android/phone","POST",{phone:el("tg-phone").value}))},"Получить код"),
    h("button",{class:"btn",onclick:()=>act(()=>api("/api/telegram/login","POST"))},"Вход по QR (другой экран)"));
  if(t.state==="phone_wait")return h("div",{class:"stack"},t.error&&h("p",{class:"err small"},t.error),h("input",{id:"tg-code",type:"text",inputmode:"numeric",autocomplete:"one-time-code",placeholder:"Код Telegram"}),h("button",{class:"btn primary",onclick:()=>act(()=>api("/api/android/code","POST",{code:el("tg-code").value}))},"Подтвердить"));
  if(["phone_request","phone_check","qr_request"].includes(t.state))return h("p",{},"Ожидаем Telegram…");'''),
    ('На телефоне: Telegram → Настройки → Устройства → Подключить устройство, и наведите камеру.', 'QR требует второго экрана. Для входа только на этом телефоне используйте номер телефона.'),
    ('Запускать при входе в macOS','Автозапуск Android недоступен'),
    ('autostart: c("auto-start")','autostart: false'),
    ('h("div", { class: "card" }, chk("auto-start", "Автозапуск Android недоступен", s.autostart)),','h("p", {class:"muted small"}, "Фоновая работа зависит от Android."),'),
])
with (dst/"sf/static/app.css").open("a") as f:
    f.write("\n@media(max-width:520px){.top{flex-direction:column;align-items:stretch}.nav button{flex:1;padding:12px 4px;min-width:0}.btn{min-height:44px}.row{flex-wrap:wrap}.qr{max-width:100%;height:auto}.seg button{min-height:44px}input,textarea,select{font-size:16px!important}}\n")
