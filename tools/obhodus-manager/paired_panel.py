"""Unified Users screen; no secrets until explicit export."""
import html

def panel(csrf,request):
 return '''<div id="paired-users"><h2 class="screen-title">Пользователи</h2><button id="pair-open" class="pair-primary" type="button">＋ Добавить пользователя</button>
<p id="pair-feedback" class="muted" role="status" aria-live="polite"></p><section id="pair-form-card" hidden><form id="pair-form" data-managed-submit="true"><label>Имя<input name="name" required maxlength="80" placeholder="Например, Pixel 10" autocomplete="off"></label><fieldset><legend>Доступ</legend><label><input type="radio" name="mode" value="both" checked> LTE и Wi-Fi</label><label><input type="radio" name="mode" value="lte"> Только LTE</label><label><input type="radio" name="mode" value="wifi"> Только Wi-Fi</label></fieldset><label class="pair-owner"><input type="checkbox" name="owner"> Для себя (владелец)</label><p id="pair-setup" class="muted" hidden>Для выпуска Wi-Fi сначала настройте подключение сервера. <button id="pair-template-open" class="pair-secondary" type="button">Настроить Wi-Fi</button></p><button class="pair-primary" type="submit">Создать ключ</button><button type="button" class="pair-secondary" id="pair-cancel">Отмена</button></form></section>
<div id="pair-template-host" hidden></div><div id="pair-list" aria-busy="false"></div><button id="pair-retry-list" type="button" class="pair-secondary" hidden>Повторить загрузку списка</button><section id="pair-export" hidden tabindex="-1"><h2 id="pair-export-title">Ключ</h2><p class="muted">Передайте только владельцу устройства.</p><div class="actions"><button id="pair-copy" type="button">Копировать</button><button id="pair-save" type="button" hidden>Скачать .conf</button><button id="pair-qr" type="button" hidden>QR-код</button></div><p id="pair-local-feedback" role="status" aria-live="polite"></p><textarea id="pair-secret" readonly rows="5" autocomplete="off" spellcheck="false" aria-label="Конфигурация"></textarea><img id="pair-qr-image" hidden alt="QR-код конфигурации"><button id="pair-close" class="pair-secondary" type="button">Закрыть</button></section>
<details class="pair-legacy" id="pair-global-more"><summary>Дополнительно</summary><section id="pair-migration"><details><summary>Переход со старых ключей</summary><p>Сначала выпустите доступ «Для себя», установите оба новых профиля и отдельно проверьте интернет по LTE и Wi-Fi. Подтвердите проверку в карточке. После этого удаляйте только ненужные старые ключи по одному. Исходные защищённые ключи остаются резервом.</p><button id="pair-legacy-revoke" type="button" class="pair-secondary">Отозвать все старые ключи LTE</button></details></section><details class="pair-legacy"><summary>Ранее созданные Wi-Fi-ключи</summary><div id="pair-old-wifi"></div></details><div id="pair-old-lte"></div><details id="pair-archive" hidden><summary>Удалённые пользователи</summary><div id="pair-archive-list"></div></details><button id="pair-refresh" type="button" class="pair-secondary">Обновить список</button></details><input id="pair-csrf" type="hidden" value="'''+html.escape(csrf,quote=True)+'''"><input id="pair-request" type="hidden" value="'''+html.escape(request,quote=True)+'''"></div>'''

CSS='''#paired-users{margin-bottom:10px}#paired-users .pair-primary{width:100%;min-height:50px;border-radius:14px;background:#c5f64b;color:#35451e;font-weight:650;font-size:16px;border:1px solid #c5f64b}#paired-users .pair-secondary{width:100%;min-height:44px;background:transparent;color:var(--ink);border:1px solid var(--edge);border-radius:11px;margin:6px 0}#pair-form{display:grid;gap:12px}#pair-form label{display:flex;align-items:center;gap:8px;font-size:14px}#pair-form>label:first-child{display:grid;gap:5px}#pair-form input[name=name]{width:100%;min-height:44px}#pair-form fieldset{margin:0;padding:8px 10px;border:1px solid var(--edge);border-radius:12px;display:grid;gap:4px}#pair-form fieldset label{min-height:40px}#pair-form input[type=radio],#pair-form input[type=checkbox]{accent-color:#86b500;width:20px;height:20px}#paired-users .pair-card{padding:14px;border:1px solid var(--edge);border-radius:16px}#paired-users .pair-card h2{margin:0 0 8px;overflow-wrap:anywhere;font-size:18px}#paired-users .pair-card small{display:block;color:var(--muted);line-height:1.35}#paired-users .pair-card .good{color:#598200}#paired-users .pair-card .warn{color:#a63a35}#paired-users .pair-line{padding:10px 0;border-top:1px solid var(--edge)}#paired-users .pair-line:first-of-type{border-top:0}#paired-users .pair-line-head{display:flex;align-items:center;justify-content:space-between;gap:8px}#paired-users .actions{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:7px;margin-top:8px}#paired-users .actions button{min-height:44px;padding:8px 5px;background:transparent;color:var(--ink);border:1px solid var(--edge);border-radius:10px;overflow-wrap:normal;white-space:normal}#paired-users .actions button.pair-danger{color:#a63a35}#pair-export textarea{width:100%;max-width:100%;background:var(--surface);color:var(--ink);border:1px solid var(--edge);border-radius:12px;padding:12px;resize:vertical;font:12px ui-monospace,monospace;overflow-wrap:anywhere;margin-top:10px}#pair-qr-image{width:min(100%,320px);height:auto;display:block;margin:10px auto;background:#fff}#pair-feedback:empty,#pair-local-feedback:empty{display:none}#pair-feedback:not(:empty){position:sticky;top:8px;z-index:3;background:var(--surface);padding:10px;border:1px solid var(--edge);border-radius:11px;overflow-wrap:anywhere}#pair-export{position:relative;scroll-margin-bottom:100px}#paired-users .pair-card .pair-summary{font-size:13px;margin:6px 0}#paired-users .pair-more, #pair-result-actions details{margin-top:6px}#paired-users .pair-more summary{min-height:44px;color:var(--muted);font-size:14px}#paired-users .actions button.pair-primary{background:#c5f64b;color:#35451e;border-color:#c5f64b}#pair-local-feedback{color:var(--ink);font-size:14px}.pair-legacy,.legacy-access{background:var(--surface);border:1px solid var(--edge);border-radius:15px;padding:0 12px;margin:8px 0}.pair-legacy>summary,.legacy-access>summary{min-height:48px}.pair-owner{min-height:44px}@media(max-width:480px){#paired-users .actions{grid-template-columns:repeat(2,minmax(0,1fr))}#paired-users .actions:has(>button:only-child){grid-template-columns:1fr}}'''
JS=r'''
/* PAIRED_USERS_START */
(()=>{const $=id=>document.getElementById(id),root=$("paired-users");if(!root)return;const csrf=$("pair-csrf").value;let request=$("pair-request").value,working=false,requested=false,epoch=0,secret="",secretType="",secretId="",secretName="",url="",state=null,refreshEpoch=0,newUser="",cardMessages=new Map();
const active=()=>document.documentElement.dataset.activeScreen==="access"&&!document.hidden;
const el=(tag,txt,cls)=>{let n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n};const say=t=>$("pair-feedback").textContent=t;
function localMessage(id,t){if(t)cardMessages.set(id,t);else cardMessages.delete(id);const c=[...$("pair-list").children].find(x=>x.dataset.uid===id);if(c){const n=c.querySelector(".pair-card-feedback");if(n)n.textContent=t||""}}
function wifiProof(w){return !!(w?.active&&!state?.wifi?.locked)}
function lteProof(l){return !!(l?.active&&l.confirmed&&state?.ktalk_sync!==false)}
function button(label,fn,cls){const b=el("button",label,cls);b.type="button";b.addEventListener("click",fn);return b}
function clearExport(){epoch++;secret="";secretType="";secretId="";secretName="";$("pair-secret").value="";$("pair-local-feedback").textContent="";$("pair-qr-image").hidden=true;$("pair-qr-image").removeAttribute("src");$("pair-export").hidden=true;if(url){URL.revokeObjectURL(url);url=""}}
function newId(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("")}
async function fetchBound(url,opts={},ms=45000,format="json"){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),ms);try{const r=await fetch(url,{...opts,cache:"no-store",credentials:"same-origin",signal:controller.signal});if(!r.ok){let msg="Действие не подтверждено.";try{msg=(await r.json()).error||msg}catch(_){}throw Error(msg)}return format==="qr"?await r.blob():await r.json()}catch(e){if(e.name==="AbortError"||e instanceof TypeError)throw Error("Ответ не получен. Проверьте карточку; повтор по тому же запросу не создаёт лишний ключ.");throw e}finally{clearTimeout(timer)}}
async function post(action,fields={},format="json"){return fetchBound("/",{method:"POST",headers:{Accept:format==="qr"?"image/png":"application/json","Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({csrf,action,...fields})},45000,format)}
function show(id,name,type,value){if(!active())return;clearExport();secretId=id;secretName=name;secretType=type;secret=value;$("pair-export-title").textContent=(type==="pair"?"Ключ · ":type==="pair_wifi"?"Ключ только Wi-Fi · ":type==="lte"?"LTE: ":"Wi-Fi: ")+name;$("pair-secret").value=value;$("pair-secret").hidden=false;$("pair-save").hidden=type!=="wifi";$("pair-qr").hidden=type==="wifi"&&!state?.wifi?.qr;$("pair-export").hidden=false;$("pair-export").scrollIntoView({block:"nearest",behavior:"smooth"})}
function selected(v){const t=$("pair-secret");t.hidden=false;t.value=v;t.focus({preventScroll:true});t.setSelectionRange(0,v.length);try{const copied=document.execCommand("copy");if(copied){say("Ключ скопирован.");$("pair-local-feedback").textContent="Скопировано.";return true}}catch(_){}$("pair-local-feedback").textContent="Автокопирование недоступно. Нажмите и удерживайте текст, затем выберите «Копировать».";say("Ключ готов к ручному копированию.");return false}
async function writeVisible(v){try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(v);say("Ключ скопирован.");$("pair-local-feedback").textContent="Скопировано.";return true}catch(_){return selected(v)}}
async function getConfig(id,name,type){const token=++epoch;try{const d=await post(type==="lte"?"copy_bundle":"awg_export",{id});if(active()&&token===epoch){show(id,name,type,type==="lte"?d.uri:d.config);$("pair-local-feedback").textContent="Нажмите «Копировать»."}}catch(e){if(active()&&token===epoch)say(e.message)}}
async function qr(id,name,type="wifi"){const token=++epoch;try{const blob=await post(type==="pair"?"pair_qr":type==="pair_wifi"?"pair_qr_wifi":type==="lte"?"pair_lte_qr":"awg_qr",{id},"qr");if(!active()||token!==epoch)return;const previous=secretId===id&&secretType===type?secret:"";clearExport();secret=previous;secretType=type;secretId=id;secretName=name;url=URL.createObjectURL(blob);$("pair-qr-image").src=url;$("pair-qr-image").hidden=false;$("pair-export-title").textContent="QR-код: "+name;$("pair-secret").hidden=true;$("pair-save").hidden=type!=="wifi";$("pair-qr").hidden=true;$("pair-export").hidden=false;$("pair-export").scrollIntoView({block:"nearest",behavior:"smooth"})}catch(e){if(active()&&token===epoch){say(e.message);if(type==="pair"||type==="pair_wifi"){localMessage(id,e.message);await refresh()}}}}
async function ensureSecret(){if(secret)return secret;const token=epoch,id=secretId;if(!id)return "";const d=await post(secretType==="pair"?"pair_export":secretType==="pair_wifi"?"pair_export_wifi":secretType==="lte"?"copy_bundle":"awg_export",{id});if(active()&&token===epoch&&id===secretId){secret=d.uri||d.config;$("pair-secret").value=secret;return secret}return ""}
$("pair-copy").addEventListener("click",async()=>{try{const v=secret||await ensureSecret();if(!v)throw Error("Ключ недоступен. Повторите экспорт.");if(active())await writeVisible(v)}catch(e){if(active()){$("pair-local-feedback").textContent=e.message;say(e.message)}}});$("pair-save").addEventListener("click",async()=>{try{const v=await ensureSecret();if(!v)return;const u=URL.createObjectURL(new Blob([v],{type:"text/plain;charset=utf-8"}));const a=el("a");a.href=u;a.download="Obhodus-"+(secretName.replace(/[^\p{L}\p{N}_-]/gu,"-").slice(0,40)||"wifi")+".conf";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}catch(e){if(active())say(e.message)}});$("pair-qr").addEventListener("click",()=>{if(secretId)qr(secretId,secretName,secretType)});$("pair-close").addEventListener("click",clearExport);
function bytes(n){if(typeof n!=="number"||!Number.isFinite(n)||n<0)return "—";const units=["Б","КБ","МБ","ГБ","ТБ","ПБ","ЭБ"];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++}return n.toLocaleString("ru-RU",{maximumFractionDigits:i===0?0:1})+" "+units[i]}
function traffic(row){return el("small",row?.traffic?"Счётчик: ↓ "+bytes(row.traffic.download)+" · ↑ "+bytes(row.traffic.upload):"Трафик: недоступно","muted")}
async function action(op,id,name,confirmText){if(working)return;if(confirmText&&!confirm(confirmText))return;working=true;try{await post(op,{id});if(active()){clearExport();say("Готово.");await refresh()}}catch(e){if(active()){say(e.message);await refresh()}}finally{working=false}}
async function deleteUser(u,verify=false){
 if(working)return;
 if(!verify&&!confirm("Удалить пользователя «"+u.name+"» и все его управляемые ключи LTE и Wi-Fi? Если часть отзыва не подтвердится, карточка останется для повтора."))return;
 working=true;clearExport();localMessage(u.id,"Проверяем удаление…");say(verify?"Проверяем отзыв…":"Удаляем пользователя…");
 try{const r=await post(verify?"pair_delete_verify":"pair_delete",verify?{id:u.id}:{id:u.id,proof:"delete_user"});if(active()){localMessage(u.id,r.message);say(r.message);await refresh()}}
 catch(e){if(active()){localMessage(u.id,e.message);say(e.message);await refresh()}}
 finally{working=false}
}
function row(title,status,good){const n=el("div",undefined,"pair-line"),h=el("div",undefined,"pair-line-head");h.append(el("b",title),el("small",status,good?"good":"warn"));n.append(h);return n}
function wifiRow(uid,name,w,owner,legacy=false){const status={active:"Доступ открыт",blocked:"Заблокирован",retry_block:"Повторите блокировку",retry_unblock:"Повторите разблокировку",unconfirmed:"Не подтверждён",conflict:"Требуется проверка"}[w?.status]||"Недоступен";const n=row("Wi-Fi",status,w?.active);if(w?.active)n.append(traffic(w));const a=el("div",undefined,"actions");if(w?.active&&!state?.wifi?.locked){a.append(button("Конфиг",()=>getConfig(uid,name,"wifi")));if(state?.wifi?.qr)a.append(button("QR-код",()=>qr(uid,name)))}if(w&&!state?.wifi?.locked&&!owner&&!w.protected&&w.status!=="conflict"){if(w.status==="active"||w.status==="retry_block")a.append(button("Блокировать",()=>action("awg_block",uid,name,"Временно заблокировать Wi-Fi для «"+name+"»?")));if(w.status==="blocked"||w.status==="retry_unblock")a.append(button("Разблокировать",()=>action("awg_unblock",uid,name)));if(legacy&&state.migration_ready)a.append(button("Удалить",()=>action("awg_delete",uid,name,"Удалить Wi-Fi ключ «"+name+"» навсегда?"),"pair-danger"))}if(w?.protected)n.append(el("small","Исходная конфигурация защищена."));n.append(a);return n}
function lteRow(u,l){const status=l?.active?(l.confirmed?"МТС подтверждён":"Нужно подтвердить синхронизацию"):l?"Заблокирован":"Недоступен";const n=row("LTE · МТС и Толк",status,l?.active&&l.confirmed);if(l){n.append(el("small",state.ktalk_sync===true?"Толк подтверждён":state.ktalk_sync===false?"Толк: ключи не совпадают":"Толк: применение не подтверждено"));const tr=el("small");tr.append("МТС ",el("span",bytes(l.mts_traffic))," · Толк ",el("span",bytes(l.ktalk_traffic)));tr.children[0].dataset.user=l.kid;tr.children[1].dataset.ktalkUser=l.kid;n.append(tr)}const a=el("div",undefined,"actions");if(l?.active&&l.confirmed&&state.ktalk_sync==null)a.append(button("Синхронизировать LTE",()=>syncLTE(u.id),"pair-sync-btn"));if(u.lte==="ready"&&lteProof(l))a.append(button("Копировать LTE",()=>getConfig(u.id,u.name,"lte")),button("QR LTE",()=>qr(u.id,u.name,"lte")));if(l&&l.confirmed&&!u.owner&&u.lte!=="pending"){if(l.active)a.append(button("Блокировать",()=>action("block",u.id,u.name,"Временно заблокировать LTE для «"+u.name+"»?")));else a.append(button("Разблокировать",()=>action("enable",u.id,u.name)));}n.append(a);return n}
function shortStatus(side,u,l,w){const requested=u[side];if(requested==="not_requested")return null;
 let label=side==="lte"?"LTE":"Wi-Fi",v=side==="lte"?l:w;
 if(requested==="pending")return el("small",label+" · не готов","warn");
 if(!v)return el("small",label+" · недоступен","warn");
 if(!v.active)return el("small",label+(side==="wifi"&&v.status!=="blocked"?" · проверить":" · заблокирован"),"warn");
 if(side==="lte"){if(!l.confirmed)return el("small","МТС Линк · проверить","warn");return el("small","LTE · МТС Линк ✓","good")}
 return el("small",label+" ✓","good")}
function render(d){state=d;setupChoice();const list=$("pair-list"),old=$("pair-old-wifi");const open=new Set([...list.querySelectorAll(".pair-card .pair-more[open]")].map(x=>x.closest(".pair-card").dataset.uid));list.replaceChildren();old.replaceChildren();const ids=new Set([...d.users,...(d.archived||[])].map(u=>u.id));const ws=new Map((d.wifi?.rows||[]).map(w=>[w.id,w]));
 if(!d.users.length)list.append(el("p","Пока нет пользователей. Создайте первый ключ для себя или другого устройства.","muted"));
 for(const u of d.users){const c=el("section",undefined,"pair-card");c.dataset.uid=u.id;c.tabIndex=-1;if(u.id===newUser)c.dataset.new="yes";const h=el("h2",u.name);if(u.owner)h.append(el("span"," · Владелец","pair-owner-label"));c.append(h);
 const l=d.lte?.[u.id],w=ws.get(u.id),status=el("div",undefined,"pair-summary");
 if(u.deletion){c.append(el("small","Удаление не завершено","warn"));const note=el("p",[u.deletion.lte==="absent"?"LTE: ключ удалён":u.deletion.lte==="pending"?"LTE: не подтверждён":"",u.deletion.wifi==="absent"?"Wi-Fi: ключ удалён":u.deletion.wifi==="pending"?"Wi-Fi: не подтверждён":"",u.deletion.reserve==="mismatch"?"Толк: список не совпадает":""].filter(Boolean).join(" · "),"pair-warning");c.append(note,button("Повторить удаление",()=>deleteUser(u),"pair-secondary pair-delete-user"));const f=el("p",cardMessages.get(u.id)||"","pair-card-feedback");f.setAttribute("role","status");c.append(f);list.append(c);continue}
 for(const side of ["lte","wifi"]){const n=shortStatus(side,u,l,w);if(n)status.append(n)}if(u.lte!=="not_requested"&&l?.active&&l.confirmed)status.append(el("small",state.ktalk_sync===true?"Толк ✓":state.ktalk_sync===false?"Толк · ключи не совпадают":"Толк · не проверен",state.ktalk_sync===true?"good":state.ktalk_sync===false?"warn":"muted"));c.append(status);
 const combinedRow=el("div",undefined,"actions pair-key-actions");combined(combinedRow,u,u.name);if(combinedRow.children.length)c.append(combinedRow);
 const more=el("details",undefined,"pair-more");more.open=open.has(u.id);more.append(el("summary","Ещё"));if(u.lte!=="not_requested")more.append(lteRow(u,l));if(u.wifi!=="not_requested")more.append(wifiRow(u.id,u.name,w,u.owner||u.wifi==="pending"));
 if(u.lte==="pending"||u.wifi==="pending"){c.append(el("p","Не все ключи созданы. Готовый доступ сохранён.","pair-warning"));c.append(button("Повторить выпуск",()=>action("pair_retry",u.id,u.name),"pair-secondary"));more.append(el("small","Если существующий LTE-ключ не подтверждён, сначала синхронизируйте LTE."))}
 if(u.owner){more.append(el("small",u.tested?"Профили проверены владельцем. Старые защищённые ключи сохранены.":"Новый доступ защищён от удаления. Проверьте два профиля на телефоне; перед отзывом старых ключей нужна проверка обоих LTE-транспортов."));
 if(!u.tested&&u.lte==="ready"&&u.wifi==="ready"&&l?.active&&l.confirmed&&state.ktalk_sync===true&&w?.active)c.append(button("Я проверил LTE и Wi-Fi",async()=>{if(!confirm("Подтверждаете, что оба новых профиля установлены и реально работают на вашем устройстве? Старые ключи пока останутся."))return;try{await post("pair_attest",{id:u.id,proof:"tested_both"});say("Проверка владельца сохранена.");await refresh()}catch(e){say(e.message)}},"pair-owner-check"))}
 if(!u.owner){const del=button("Удалить пользователя",()=>deleteUser(u),"pair-secondary pair-delete-user");
 const noTrackedKeys=(u.lte==="not_requested"||(!l&&state.lte_ready))&&(u.wifi==="not_requested"||(!w&&state.wifi?.ready));
 if(noTrackedKeys){c.append(el("small","Управляемых ключей в карточке нет.","muted"),del)}else more.append(del)}
 const feedback=el("p",cardMessages.get(u.id)||"","pair-card-feedback");feedback.setAttribute("role","status");c.append(feedback,more);list.append(c)}
 if(!d.wifi?.ready)old.append(el("p","Wi-Fi недоступен. Повторите проверку.","muted"));
 for(const w of d.wifi?.rows||[]){if(ids.has(w.id))continue;const c=el("section",undefined,"pair-card");c.append(el("h2",w.name),wifiRow(w.id,w.name,w,false,true));old.append(c)}
 for(const w of d.wifi?.prior||[]){const c=el("section",undefined,"pair-card");c.append(el("h2",w.address),traffic(w),el("small",w.can_revoke?"Закрытый ключ не сохранён. Экспорт недоступен.":"Защищённое подключение. Экспорт недоступен."));if(w.can_revoke&&!d.wifi.locked&&d.migration_ready)c.append(button("Отозвать старый ключ",()=>action("awg_revoke_existing",w.id,w.address,"Отозвать выбранный старый ключ «"+w.address+"» навсегда?"),"pair-danger"));old.append(c)}
 if(!d.migration_ready)old.append(el("small","Отзыв прежних ключей доступен после подтверждения обоих новых профилей владельца."));
 const archive=$("pair-archive-list");archive.replaceChildren();$("pair-archive").hidden=!(d.archived||[]).length;
 for(const u of d.archived||[]){const c=el("section",undefined,"pair-card");c.append(el("h2",u.name),el("small",u.reserve==="unverified"?"Удалён из списка. Контур.Толк не подтвердил отзыв.":"Удалён из списка. Управляемые ключи отсутствуют.",u.reserve==="unverified"?"warn":"muted"));if(u.reserve==="unverified")c.append(button("Проверить отзыв",()=>deleteUser(u,true),"pair-secondary"));archive.append(c)}
 document.querySelectorAll('.legacy-access form.delete-form button').forEach(b=>b.disabled=!d.migration_ready)}
async function refresh(){if(!active())return;const token=++refreshEpoch;requested=true;$("pair-list").setAttribute("aria-busy","true");$("pair-retry-list").hidden=true;try{const d=await fetchBound("/?view=paired-status",{},18000);if(active()&&token===refreshEpoch){render(d);if($("pair-feedback").textContent==="Не удалось загрузить пользователей. Повторите.")say("")}}catch(e){if(active()&&token===refreshEpoch){say("Не удалось загрузить пользователей. Повторите.");$("pair-retry-list").hidden=false}}finally{if(token===refreshEpoch)$("pair-list").setAttribute("aria-busy","false")}}
function setupChoice(){const f=$("pair-form");for(const radio of f.querySelectorAll("[name=mode]"))radio.disabled=f.elements.owner.checked&&radio.value!=="both";const show=!state?.wifi?.template&&(f.elements.owner.checked||f.elements.mode.value!=="lte");$("pair-setup").hidden=$("pair-form-card").hidden||!show}
function openSetup(){document.dispatchEvent(new CustomEvent("pair-template-open"))}
$("pair-template-open").addEventListener("click",openSetup);
document.addEventListener("awg-template-saved",()=>{if(active()){say("Wi-Fi настроен. Выпустите ключи.");refresh()}});
$("pair-form").addEventListener("change",setupChoice);
async function copyUnified(id,name,wifiOnly=false){
 clearExport();localMessage(id,"");const token=epoch;say("Получаем ключ…");let data;
 const task=post(wifiOnly?"pair_export_wifi":"pair_export",{id}).then(d=>{if(typeof d.uri!=="string"||!d.uri.startsWith("obhodus://import/v1/"))throw Error("Получен некорректный ключ.");data=d.uri;return data});
 let direct=null;
 // ClipboardItem with a Promise preserves gesture on Safari; never writes when response is stale.
 if(navigator.clipboard?.write&&typeof ClipboardItem==="function"){
  try{direct=navigator.clipboard.write([new ClipboardItem({"text/plain":task.then(v=>{if(!active()||token!==epoch)throw Error("Отменено");return new Blob([v],{type:"text/plain"})})})]);direct.catch(()=>{})}catch(_){}
 }
 try{const v=await task;if(!active()||token!==epoch)return;
 if(direct){try{await direct;if(active()&&token===epoch)say(wifiOnly?"Скопирован ключ только Wi-Fi.":"Ключ скопирован. Передавайте его только владельцу.");return}catch(_){}}
 try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(v);if(active()&&token===epoch)say(wifiOnly?"Скопирован ключ только Wi-Fi.":"Ключ скопирован. Передавайте его только владельцу.")}
 catch(_){if(active()&&token===epoch){show(id,name,wifiOnly?"pair_wifi":"pair",v);selected(v)}}
 }catch(e){if(active()&&token===epoch){localMessage(id,e.message);say(e.message);await refresh()}}
}
async function syncLTE(id){
 if(working)return;working=true;clearExport();localMessage(id,"Проверяем LTE…");say("Проверяем и синхронизируем LTE…");
 document.querySelectorAll(".pair-sync-btn").forEach(b=>b.disabled=true);
 try{const r=await post("pair_sync_lte",{id});if(active()){localMessage(id,r.message);say(r.message);await refresh()}}
 catch(e){if(active()){localMessage(id,e.message);say(e.message);await refresh()}}
 finally{working=false;document.querySelectorAll(".pair-sync-btn").forEach(b=>b.disabled=false)}
}
function combined(a,d,name){
 const l=state?.lte?.[d.id],w=state?.wifi?.rows?.find(r=>r.id===d.id);
 const wantsLTE=d.lte!=="not_requested",wantsWifi=d.wifi!=="not_requested";
 const lteReady=d.lte==="ready"&&lteProof(l),wifiReady=d.wifi==="ready"&&wifiProof(w);
 if((!wantsLTE||lteReady)&&(!wantsWifi||wifiReady)){
 a.append(button("Копировать",()=>copyUnified(d.id,name),"pair-primary"),
 button("QR-код",()=>qr(d.id,name,"pair"),"pair-qr-btn"));return}
 if(wantsLTE&&l?.active&&!lteReady){
 a.classList.add("pair-recovery-actions");
 const btn=button("Синхронизировать LTE",()=>syncLTE(d.id),"pair-sync-btn");
 btn.title="Подтвердить текущий список LTE-ключей. Новые ключи не создаются.";
 a.append(btn);
 if(wifiReady&&wantsWifi)a.append(button("Копировать только Wi-Fi",()=>copyUnified(d.id,name,true),"pair-wifi-only-btn"));
 return}
 if(wifiReady&&wantsLTE&&wantsWifi){a.classList.add("pair-recovery-actions");a.append(button("Копировать только Wi-Fi",()=>copyUnified(d.id,name,true),"pair-wifi-only-btn"));return}
 if(d.lte!=="pending"&&d.wifi!=="pending")a.append(el("small","Ключ пока недоступен. Подробнее в «Ещё».","warn"));
}
window.addEventListener("pagehide",clearExport)
document.addEventListener("visibilitychange",()=>{if(document.hidden)clearExport()})
function focusNew(id){const c=[...$("pair-list").children].find(x=>x.dataset.uid===id);if(c){c.scrollIntoView({block:"nearest",behavior:"smooth"});c.focus({preventScroll:true})}}
function form(open){$("pair-form-card").hidden=!open;$("pair-open").hidden=open;if(open)$("pair-form").elements.name.focus();else document.dispatchEvent(new CustomEvent("pair-template-close"));setupChoice()}
$("pair-open").addEventListener("click",()=>{clearExport();newUser="";say("");form(true)});$("pair-cancel").addEventListener("click",()=>{if(!working){form(false);say("")}});$("pair-form").elements.owner.addEventListener("change",e=>{if(e.target.checked)$("pair-form").querySelector('[value="both"]').checked=true});$("pair-form").addEventListener("submit",async e=>{e.preventDefault();if(working)return;const f=e.target,name=f.elements.name.value,owner=f.elements.owner.checked,mode=owner?"both":f.elements.mode.value;if(mode!=="lte"&&state?.wifi?.ready&&!state?.wifi?.template){openSetup();say("Сначала один раз подтвердите профиль Wi-Fi. Имя пользователя сохранено в форме.");return}working=true;const submit=f.querySelector('[type=submit]');submit.disabled=true;submit.textContent="Создаём ключ…";$("pair-cancel").disabled=true;say("Создаём ключ…");try{const d=await post("pair_issue",{id:request,name,mode,owner:owner?"yes":"no"});request=newId();f.reset();form(false);if(active()){newUser=d.id;say(d.lte==="pending"||d.wifi==="pending"?"Не все ключи созданы. Повторите выпуск в карточке.":"Ключ создан.");await refresh();focusNew(d.id)}}catch(err){if(active()){say(err.message);await refresh()}}finally{working=false;submit.disabled=false;submit.textContent="Создать ключ";$("pair-cancel").disabled=false}});$("pair-refresh").addEventListener("click",refresh);$("pair-retry-list").addEventListener("click",refresh);const legacy=root.parentElement.querySelector(".legacy-access");if(legacy)$("pair-old-lte").append(legacy);
$("pair-legacy-revoke").addEventListener("click",async()=>{if(working)return;working=true;try{const d=await post("pair_legacy_preview");if(!active())return;if(!d.count){say("Старых LTE-ключей для отзыва нет.");return}if(!confirm("Отозвать "+d.count+" старых LTE-ключей? Новый доступ и ключ владельца останутся. Отменить это действие нельзя."))return;const r=await post("pair_legacy_revoke",{id:d.token});if(active()){say(r.message);await refresh()}}catch(e){if(active())say(e.message)}finally{working=false}});

let was=false;function visible(){if(active()){if(!requested)refresh();was=true}else if(was){was=false;requested=false;refreshEpoch++;clearExport();newUser="";cardMessages.clear();form(false);say("")}}new MutationObserver(visible).observe(document.documentElement,{attributes:true,attributeFilter:["data-active-screen"]});document.addEventListener("visibilitychange",visible);visible();
})();
/* PAIRED_USERS_END */
'''

CSS += """
#paired-users .pair-card{padding:12px;margin:8px 0}
#paired-users .pair-card h2{margin:0 0 4px;line-height:1.35;font-size:17px}
#paired-users .pair-card .pair-summary{font-size:13px;margin:2px 0 8px;display:flex;flex-wrap:wrap;gap:4px 10px}
#paired-users .pair-card .pair-summary small{display:inline}
#paired-users .pair-card .pair-owner-label{font-size:12px;font-weight:500;color:var(--muted);white-space:nowrap;margin-left:5px}
#paired-users .pair-card .pair-key-actions{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);margin:7px 0 0;gap:8px}
#paired-users .pair-card .pair-key-actions button{min-height:44px;font-size:14px;line-height:1.25;font-weight:600;white-space:nowrap;padding:8px 6px}
#paired-users .pair-key-actions .pair-primary{min-height:44px;border-radius:11px;background:#c5f64b;color:#35451e;border:1px solid #c5f64b}
#paired-users .pair-key-actions .pair-qr-btn{background:var(--surface);color:var(--ink);border:1px solid var(--edge);border-radius:11px}
#paired-users .pair-more{margin-top:3px}
#paired-users .pair-more>summary{min-height:44px;font-size:14px;color:var(--muted);padding:4px 0}
#paired-users .pair-more[open]>summary{color:var(--ink)}
#paired-users .pair-owner-check{width:100%;margin-top:6px;min-height:44px;border-radius:11px;background:var(--tile);border:1px solid var(--edge);color:var(--ink);font-size:13px}
#paired-users .pair-card[data-new=yes]{outline:1px solid #8eaa32;outline-offset:1px}
#paired-users .pair-warning{margin:6px 0;font-size:13px;color:var(--warn)}
#paired-users .pair-key-actions:has(>small:only-child){grid-template-columns:1fr}
#pair-export .actions button{min-height:44px;border:1px solid var(--edge);background:var(--surface);color:var(--ink);border-radius:11px}
#pair-export .actions #pair-copy{background:#c5f64b;color:#35451e;border-color:#c5f64b}
#pair-feedback{margin:6px 0;font-size:13px}
#pair-retry-list{margin:8px 0}
#pair-list:empty[aria-busy=true]{min-height:50px}
.pair-legacy>.legacy-access,#pair-old-lte>.legacy-access{margin:8px 0;border:1px solid var(--edge)}
#paired-users .pair-legacy #pair-legacy-revoke{color:#a63a35;border-color:var(--edge)}
"""

CSS += """
#paired-users .pair-card .pair-recovery-actions{grid-template-columns:1fr}
#paired-users .pair-card .pair-recovery-actions button{white-space:normal;min-height:44px}
#paired-users .pair-card .pair-sync-btn{background:#c5f64b;color:#35451e;border:1px solid #c5f64b}
#paired-users .pair-card .pair-wifi-only-btn{background:var(--surface);color:var(--ink);border:1px solid var(--edge)}
#paired-users .pair-card-feedback{margin:8px 0 0;font-size:13px;color:var(--muted)}
#paired-users .pair-card-feedback:empty{display:none}
"""

CSS += """
#paired-users .pair-card .pair-delete-user{color:#a63a35;border-color:var(--edge);margin-top:8px}
#pair-archive{border-top:1px solid var(--edge);margin-top:8px}
#paired-users .pair-card .pair-warning{overflow-wrap:anywhere}
"""
