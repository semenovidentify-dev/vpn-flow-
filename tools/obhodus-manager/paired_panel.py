"""Unified Users screen; no secrets until explicit export."""
import html

def panel(csrf,request):
 return '''<div id="paired-users"><div class="people-head"><h2 class="screen-title">Пользователи <span id="pair-count"></span></h2><button id="pair-open" class="pair-primary" type="button" aria-label="Добавить пользователя"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg>Добавить</button></div>
<dialog id="pair-confirm" aria-labelledby="confirm-title"><h2 id="confirm-title"></h2><p id="confirm-note"></p><div class="confirm-actions"><button type="button" id="confirm-cancel" autofocus>Отмена</button><button type="button" id="confirm-remove">Удалить</button></div></dialog>
<p id="pair-feedback" class="muted" role="status" aria-live="polite"></p><section id="pair-form-card" hidden><form id="pair-form" data-managed-submit="true"><label>Имя пользователя<input name="name" required maxlength="80" placeholder="Например, Pixel 10" autocomplete="off"></label><fieldset><legend>Тип доступа</legend><label><input type="radio" name="mode" value="both" checked> LTE + Wi-Fi</label><label><input type="radio" name="mode" value="lte"> Только LTE</label><label><input type="radio" name="mode" value="wifi"> Только Wi-Fi</label></fieldset><label class="pair-owner"><input type="checkbox" name="owner"> Для себя (владелец)</label><p id="pair-setup" class="muted" hidden>Для выпуска Wi-Fi сначала настройте подключение сервера. <button id="pair-template-open" class="pair-secondary" type="button">Настроить Wi-Fi</button></p><button class="pair-primary" type="submit">Создать ключ</button><button type="button" class="pair-secondary" id="pair-cancel">Отмена</button></form></section>
<div id="pair-template-host" hidden></div><p id="pair-conflicts" hidden role="alert"></p><div id="pair-list" aria-busy="false"></div><button id="pair-retry-list" type="button" class="pair-secondary" hidden>Повторить загрузку списка</button><dialog id="pair-export" hidden aria-labelledby="pair-export-title"><h2 id="pair-export-title">Ключ</h2><p class="muted">Передайте только владельцу устройства.</p><div class="actions"><button id="pair-copy" type="button">Копировать</button><button id="pair-save" type="button" hidden>Скачать .conf</button><button id="pair-qr" type="button" hidden>QR-код</button></div><p id="pair-local-feedback" role="status" aria-live="polite"></p><textarea id="pair-secret" readonly rows="5" autocomplete="off" spellcheck="false" aria-label="Конфигурация"></textarea><img id="pair-qr-image" hidden alt="QR-код конфигурации"><button id="pair-close" class="pair-secondary" type="button">Закрыть</button></dialog>
<details class="pair-legacy" id="pair-global-more"><summary>Дополнительно</summary><section id="pair-migration"><details><summary>Переход со старых ключей</summary><p>Сначала выпустите доступ «Для себя», установите оба новых профиля и отдельно проверьте интернет по LTE и Wi-Fi. Подтвердите проверку в карточке. После этого удаляйте только ненужные старые ключи по одному. Исходные защищённые ключи остаются резервом.</p><button id="pair-legacy-revoke" type="button" class="pair-secondary">Отозвать все старые ключи LTE</button></details></section><details class="pair-legacy"><summary>Ранее созданные Wi-Fi-ключи</summary><div id="pair-old-wifi"></div></details><div id="pair-old-lte"></div><details id="pair-archive" hidden><summary>Удалённые пользователи</summary><div id="pair-archive-list"></div></details><button id="pair-refresh" type="button" class="pair-secondary">Обновить список</button></details><input id="pair-csrf" type="hidden" value="'''+html.escape(csrf,quote=True)+'''"><input id="pair-request" type="hidden" value="'''+html.escape(request,quote=True)+'''"></div>'''

JS=r'''
/* PAIRED_USERS_START */
(()=>{const $=id=>document.getElementById(id),root=$("paired-users");if(!root)return;const csrf=$("pair-csrf").value;let request=$("pair-request").value,working=false,requested=false,epoch=0,secret="",secretType="",secretId="",secretName="",url="",state=null,refreshEpoch=0,newUser="",cardMessages=new Map();
const active=()=>document.documentElement.dataset.activeScreen==="access"&&!document.hidden;
const el=(tag,txt,cls)=>{let n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n};let notice;
function say(t){clearTimeout(notice);$("pair-feedback").textContent=t;
 if(t.includes("скопирован")||t.startsWith("Скопирован")||t.startsWith("Пользователь удалён"))notice=setTimeout(()=>$("pair-feedback").textContent="",3500)
}
function localMessage(id,t){if(t)cardMessages.set(id,t);else cardMessages.delete(id);const c=[...$("pair-list").children].find(x=>x.dataset.uid===id);if(c){const n=c.querySelector(".pair-card-feedback");if(n)n.textContent=t||""}}
function wifiProof(w){return !!(w?.active&&!state?.wifi?.locked)}
function lteProof(l){return !!(l?.active&&l.confirmed)}
function icon(name){
 const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
 const shapes={copy:"M9 10a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7a2 2 0 0 1-2-2z M5 16a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2",
 qr:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h3v3h-3z M21 14v3 M14 21h3 M21 20v1",
 more:"M5 12h.2M12 12h.2M19 12h.2"};
 svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("width","18");svg.setAttribute("height","18");svg.setAttribute("aria-hidden","true");
 path.setAttribute("d",shapes[name]);path.setAttribute("stroke","currentColor");path.setAttribute("stroke-linecap","round");path.setAttribute("stroke-linejoin","round");path.setAttribute("stroke-width",name==="more"?"3.3":"1.75");path.setAttribute("fill","none");svg.append(path);return svg
}
function button(label,fn,cls){const b=el("button",label,cls);b.type="button";
 if(cls==="pair-primary"||cls==="pair-qr-btn")b.prepend(icon(cls==="pair-primary"?"copy":"qr"));
 b.addEventListener("click",async()=>{if(working||b.disabled)return;b.disabled=true;b.setAttribute("aria-busy","true");try{await fn()}finally{b.disabled=false;b.removeAttribute("aria-busy")}});return b}
function reveal(){
 const box=$("pair-export");box.hidden=false;if(!box.open)box.showModal();
}
$("pair-export").addEventListener("cancel",clearExport)
function clearExport(){if($("pair-export").open)$("pair-export").close();epoch++;secret="";secretType="";secretId="";secretName="";$("pair-secret").value="";$("pair-local-feedback").textContent="";$("pair-qr-image").hidden=true;$("pair-qr-image").removeAttribute("src");$("pair-export").hidden=true;if(url){URL.revokeObjectURL(url);url=""}}
function newId(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("")}
async function fetchBound(url,opts={},ms=45000,format="json"){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),ms);try{opts.signal?.addEventListener("abort",()=>controller.abort(),{once:true});const r=await fetch(url,{...opts,cache:"no-store",credentials:"same-origin",signal:controller.signal});if(!r.ok){let msg="Действие не подтверждено.";try{msg=(await r.json()).error||msg}catch(_){}throw Error(msg)}return format==="qr"?await r.blob():await r.json()}catch(e){if(e.name==="AbortError"||e instanceof TypeError)throw Error("Ответ не получен. Проверьте карточку. Повтор по тому же запросу не создаёт лишний ключ.");throw e}finally{clearTimeout(timer)}}
async function post(action,fields={},format="json"){return fetchBound("/",{method:"POST",headers:{Accept:format==="qr"?"image/png":"application/json","Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({csrf,action,...fields})},45000,format)}
function show(id,name,type,value){if(!active())return;clearExport();secretId=id;secretName=name;secretType=type;secret=value;$("pair-export-title").textContent=(type==="pair"?"Ключ · ":type==="pair_wifi"?"Только Wi-Fi · ":type==="pair_lte"?"Только LTE · ":type==="lte"?"LTE: ":"Wi-Fi: ")+name;$("pair-secret").value=value;$("pair-secret").hidden=false;$("pair-save").hidden=type!=="wifi";$("pair-qr").hidden=type==="wifi"&&!state?.wifi?.qr;reveal()}
function selected(v){const t=$("pair-secret");t.hidden=false;t.value=v;t.focus({preventScroll:true});t.setSelectionRange(0,v.length);try{const copied=document.execCommand("copy");if(copied){say("Ключ скопирован.");$("pair-local-feedback").textContent="Скопировано.";return true}}catch(_){}$("pair-local-feedback").textContent="Автокопирование недоступно. Нажмите и удерживайте текст, затем выберите «Копировать».";say("Ключ готов к ручному копированию.");return false}
async function writeVisible(v){try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(v);say("Ключ скопирован.");$("pair-local-feedback").textContent="Скопировано.";return true}catch(_){return selected(v)}}
async function getConfig(id,name,type){const token=++epoch;try{const d=await post(type==="lte"?"copy_bundle":"awg_export",{id});if(active()&&token===epoch){show(id,name,type,type==="lte"?d.uri:d.config);$("pair-local-feedback").textContent="Нажмите «Копировать»."}}catch(e){if(active()&&token===epoch)say(e.message)}}
async function qr(id,name,type="wifi"){const token=++epoch;try{const blob=await post(type==="pair"?"pair_qr":type==="pair_wifi"?"pair_qr_wifi":type==="pair_lte"?"pair_qr_lte":type==="lte"?"pair_lte_qr":"awg_qr",{id},"qr");if(!active()||token!==epoch)return;clearExport();secretType=type;secretId=id;secretName=name;url=URL.createObjectURL(blob);$("pair-qr-image").src=url;$("pair-qr-image").hidden=false;$("pair-export-title").textContent="QR-код: "+name;$("pair-secret").hidden=true;$("pair-save").hidden=type!=="wifi";$("pair-qr").hidden=true;reveal()}catch(e){if(active()&&token===epoch){say(e.message);if(type.startsWith("pair")){localMessage(id,e.message);await refresh()}}}}
async function ensureSecret(){const token=epoch,id=secretId;if(!id)return "";const d=await post(secretType==="pair"?"pair_export":secretType==="pair_wifi"?"pair_export_wifi":secretType==="pair_lte"?"pair_export_lte":secretType==="lte"?"copy_bundle":"awg_export",{id});if(active()&&token===epoch&&id===secretId){secret=d.uri||d.config;$("pair-secret").value=secret;return secret}return ""}
$("pair-copy").addEventListener("click",async()=>{try{const v=await ensureSecret();if(!v)throw Error("Ключ недоступен. Повторите экспорт.");if(active())await writeVisible(v)}catch(e){if(active()){secret="";$("pair-secret").value="";$("pair-local-feedback").textContent=e.message;say(e.message)}}});$("pair-save").addEventListener("click",async()=>{try{const v=await ensureSecret();if(!v)return;const u=URL.createObjectURL(new Blob([v],{type:"text/plain;charset=utf-8"}));const a=el("a");a.href=u;a.download="Obhodus-"+(secretName.replace(/[^\p{L}\p{N}_-]/gu,"-").slice(0,40)||"wifi")+".conf";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}catch(e){if(active())say(e.message)}});$("pair-qr").addEventListener("click",()=>{if(secretId)qr(secretId,secretName,secretType)});$("pair-close").addEventListener("click",clearExport);
function bytes(n){if(typeof n!=="number"||!Number.isFinite(n)||n<0)return "—";const units=["Б","КБ","МБ","ГБ","ТБ","ПБ","ЭБ"];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++}return n.toLocaleString("ru-RU",{maximumFractionDigits:i===0?0:1})+" "+units[i]}
function traffic(row){return el("small",row?.traffic?"Счётчик: ↓ "+bytes(row.traffic.download)+" · ↑ "+bytes(row.traffic.upload):"Трафик: недоступно","muted")}
async function action(op,id,name,confirmText){if(working)return;if(confirmText&&!confirm(confirmText))return;working=true;clearExport();try{const result=await post(op,{id});if(active()){say(result.lte==="pending"||result.wifi==="pending"?"Выпуск пока не завершён.":result.message||"");await refresh()}}catch(e){if(active()){say(e.message);await refresh()}}finally{working=false}}
$("confirm-cancel").onclick=()=>$("pair-confirm").close("cancel");
$("confirm-remove").onclick=()=>$("pair-confirm").close("delete");
function confirmRemoval(u){
 const box=$("pair-confirm"), retry=!!u.deletion;
 $("confirm-title").textContent=retry?"Повторить удаление?":"Удалить «"+u.name+"»?";
 $("confirm-note").textContent=(retry?u.name+" · ":"")+
 ({lte:"Отзовём ключ МТС Линк и Контур.Толка.",wifi:"Отзовём профиль Wi-Fi.",both:"Отзовём доступ к МТС Линк, Контур.Толку и Wi-Fi."}[u.mode])+
 " Если сервер не ответит, проверку можно будет повторить.";
 $("confirm-remove").textContent=retry?"Повторить":"Удалить";
 box.returnValue="cancel";box.showModal();
 return new Promise(resolve=>box.addEventListener("close",()=>resolve(box.returnValue==="delete"),{once:true}))
}
async function deleteUser(u,verify=false){
 if(working||(!verify&&!(await confirmRemoval(u)))||!active())return;
 working=true;clearExport();localMessage(u.id,"Проверяем отзыв…");say("");
 try{
  const r=await post(verify?"pair_delete_verify":"pair_delete",verify?{id:u.id}:{id:u.id,proof:"delete_user"});
  if(active()){
   localMessage(u.id,"");say(r.archived?r.message:"");await refresh();
   if(!r.archived)focusNew(u.id)
  }
 }catch(e){if(active()){localMessage(u.id,e.message);say(verify?e.message:"");await refresh()}}
 finally{working=false}
}
function row(title,status,good){const n=el("div",undefined,"pair-line"),h=el("div",undefined,"pair-line-head");h.append(el("b",title),el("small",status,good?"good":"warn"));n.append(h);return n}
function wifiRow(uid,name,w,owner,legacy=false){const status={active:"Доступ открыт",blocked:"Заблокирован",retry_block:"Повторите блокировку",retry_unblock:"Повторите разблокировку",unconfirmed:"Не подтверждён",conflict:"Требуется проверка"}[w?.status]||"Недоступен";const n=row("Wi-Fi",status,w?.active);if(w?.active)n.append(traffic(w));const a=el("div",undefined,"actions");if(w?.active&&!state?.wifi?.locked){a.append(button("Конфиг",()=>getConfig(uid,name,"wifi")));if(state?.wifi?.qr)a.append(button("QR-код",()=>qr(uid,name)))}if(w&&!state?.wifi?.locked&&!owner&&!w.protected&&w.status!=="conflict"){if(w.status==="active"||w.status==="retry_block")a.append(button("Блокировать",()=>action("awg_block",uid,name,"Временно заблокировать Wi-Fi для «"+name+"»?")));if(w.status==="blocked"||w.status==="retry_unblock")a.append(button("Разблокировать",()=>action("awg_unblock",uid,name)));if(legacy&&state.migration_ready)a.append(button("Удалить",()=>action("awg_delete",uid,name,"Удалить Wi-Fi ключ «"+name+"» навсегда?"),"pair-danger"))}if(w?.protected)n.append(el("small","Исходная конфигурация защищена."));n.append(a);return n}
function lteRow(u,l){const status=l?.conflict?"Профиль изменился":l?.active?(l.confirmed?"МТС подтверждён":"Нужно подтвердить синхронизацию"):l?"Заблокирован":"Недоступен";const n=row("LTE · МТС и Толк",status,l?.active&&l.confirmed);if(l){n.append(el("small",state.ktalk_sync===true?"Толк подтверждён":state.ktalk_sync===false?"Толк: ключи не совпадают":"Толк: применение не подтверждено"));const tr=el("small");tr.append("МТС ",el("span",bytes(l.mts_traffic))," · Толк ",el("span",bytes(l.ktalk_traffic)));tr.children[0].dataset.user=l.kid;tr.children[1].dataset.ktalkUser=l.kid;n.append(tr)}const a=el("div",undefined,"actions");if(l?.active&&l.confirmed&&!l.conflict&&state.ktalk_sync!==true)a.append(button("Синхронизировать LTE",()=>syncLTE(u.id),"pair-sync-btn"));if(u.lte==="ready"&&lteProof(l))a.append(button("Копировать LTE",()=>getConfig(u.id,u.name,"lte")),button("QR LTE",()=>qr(u.id,u.name,"lte")));if(l&&l.confirmed&&!u.owner&&u.lte!=="pending"){if(l.active)a.append(button("Блокировать",()=>action("block",u.id,u.name,"Временно заблокировать LTE для «"+u.name+"»?")));else a.append(button("Разблокировать",()=>action("enable",u.id,u.name)));}n.append(a);return n}
function shortStatus(side,u,l,w){const requested=u[side];if(requested==="not_requested")return null;
 let label=side==="lte"?"LTE":"Wi-Fi",v=side==="lte"?l:w;
 if(requested==="pending")return el("small",label+" · не готов","warn");
 if(!v)return el("small",label+((side==="wifi"?state.wifi?.ready:state.lte_read)?" · нет профиля":" · нет связи"),"warn");
 if(v.conflict||v.status==="conflict")return el("small",label+" · конфликт","warn");
 if(side==="lte"&&!l.confirmed)return el("small","МТС · не подтверждён","warn");
 if(!v.active)return el("small",label+(side==="wifi"&&v.status!=="blocked"?" · проверить":" · заблокирован"),"warn");
 const chip=el("small",label,"good");chip.setAttribute("aria-label",label+" доступен");return chip}
function render(d){
 state=d;setupChoice();$("pair-count").textContent=d.users.length;
 document.querySelectorAll('[data-live="user_count"]').forEach(n=>n.textContent=d.users.length);
 $("pair-conflicts").hidden=!d.conflicts?.length;
 $("pair-conflicts").textContent=d.conflicts?.length?"Данные профиля расходятся с сервером. Для него изменения приостановлены.":"";
 const list=$("pair-list"),old=$("pair-old-wifi");const open=new Set([...list.querySelectorAll(".pair-card .pair-more[open]")].map(x=>x.closest(".pair-card").dataset.uid));list.replaceChildren();old.replaceChildren();const ids=new Set([...d.users,...(d.archived||[])].map(u=>u.id).concat(d.conflicts||[]));const ws=new Map((d.wifi?.rows||[]).map(w=>[w.id,w]));
 if(!d.users.length)list.append(el("p","Здесь появятся пользователи. Нажмите «Добавить», чтобы создать первый ключ.","pair-empty"));
 for(const u of d.users){const c=el("section",undefined,"pair-card");c.dataset.uid=u.id;c.tabIndex=-1;if(u.id===newUser)c.dataset.new="yes";const avatar=el("span",Array.from(u.name.trim())[0]?.toLocaleUpperCase("ru")||"•","pair-initial");avatar.setAttribute("aria-hidden","true");c.append(avatar);const h=el("h2",u.name);if(u.owner)h.append(el("span"," · Владелец","pair-owner-label"));c.append(h);
 const l=d.lte?.[u.id],w=ws.get(u.id),status=el("div",undefined,"pair-summary");
 if(u.deletion){
  c.dataset.pending="yes";c.append(el("small","Удаление не завершено","warn"));
  const z=u.deletion;
  const note=el("div",undefined,"pair-warning pair-steps");
  for(const [key,label] of [["lte","МТС Линк"],["wifi","Wi-Fi"],["reserve","Толк"]]){
   const value=z[key];if(value==="not_requested")continue;
   const good=value==="absent"||value==="confirmed";
   note.append(el("span",label+" · "+(good?"отозван":value==="mismatch"?"список не совпадает":"нет подтверждения"),good?"done":""))
  }
  c.append(note,button("Повторить удаление",()=>deleteUser(u),"pair-secondary pair-delete-user"));
  const f=el("p",cardMessages.get(u.id)||"","pair-card-feedback");f.setAttribute("role","status");c.append(f);list.append(c);continue
 }
 for(const side of ["lte","wifi"]){const n=shortStatus(side,u,l,w);if(n)status.append(n)}
 if(u.lte!=="not_requested"&&state.ktalk_sync!==true)status.append(el("small",state.ktalk_sync===false?"Толк · список не совпадает":"Толк · не проверен","warn"));c.append(status);
 const combinedRow=el("div",undefined,"actions pair-key-actions");combined(combinedRow,u,u.name);if(combinedRow.children.length)c.append(combinedRow);
 const more=el("details",undefined,"pair-more");more.open=open.has(u.id);const summary=el("summary");summary.append(icon("more"));summary.setAttribute("aria-label","Управление · "+u.name);summary.title="Управление";more.append(summary);if(u.lte!=="not_requested")more.append(lteRow(u,l));if(u.wifi!=="not_requested")more.append(wifiRow(u.id,u.name,w,u.owner||u.wifi==="pending"));
 if(u.lte==="pending"||u.wifi==="pending"){c.append(el("p","Не все ключи созданы. Готовый доступ сохранён.","pair-warning"));c.append(button("Повторить выпуск",()=>action("pair_retry",u.id,u.name),"pair-secondary"));more.append(el("small","Для неподтверждённого ключа сначала выполните синхронизацию LTE."))}
 if(u.owner){more.append(el("small",u.tested?"Профили проверены владельцем. Старые защищённые ключи сохранены.":"Новый доступ защищён от удаления. Проверьте два профиля на телефоне. Перед отзывом старых ключей нужна проверка обоих LTE-транспортов."));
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
 for(const u of d.archived||[]){const c=el("section",undefined,"pair-card");c.append(el("h2",u.name),el("small",u.reserve==="unverified"?"Удалён из списка. Контур.Толк не подтвердил отзыв.":"Архив старой версии. Проверьте отзыв, чтобы удалить имя.",u.reserve==="unverified"?"warn":"muted"));c.append(button("Проверить и очистить запись",()=>deleteUser(u,true),"pair-secondary"));archive.append(c)}
 document.querySelectorAll('.legacy-access form.delete-form button').forEach(b=>b.disabled=!d.migration_ready)}
let listAbort=null;
async function refresh(){if(!active())return;listAbort?.abort();listAbort=new AbortController();const token=++refreshEpoch;requested=true;$("pair-list").setAttribute("aria-busy","true");$("pair-retry-list").hidden=true;try{const d=await fetchBound("/?view=paired-status",{signal:listAbort.signal},18000);if(active()&&token===refreshEpoch){render(d);$("pair-list").inert=false;if($("pair-feedback").textContent==="Не удалось загрузить пользователей. Повторите.")say("")}}catch(e){if(active()&&token===refreshEpoch){say("Не удалось загрузить пользователей. Повторите.");$("pair-list").inert=true;$("pair-retry-list").hidden=false}}finally{if(token===refreshEpoch)$("pair-list").setAttribute("aria-busy","false")}}
function setupChoice(){const f=$("pair-form");for(const radio of f.querySelectorAll("[name=mode]"))radio.disabled=f.elements.owner.checked&&radio.value!=="both";const show=state?.wifi?.ready&&!state?.wifi?.template&&(f.elements.owner.checked||f.elements.mode.value!=="lte");$("pair-setup").hidden=$("pair-form-card").hidden||!show}
function openSetup(){document.dispatchEvent(new CustomEvent("pair-template-open"))}
$("pair-template-open").addEventListener("click",openSetup);
document.addEventListener("awg-template-saved",()=>{if(active()){say("Wi-Fi настроен. Выпустите ключи.");refresh()}});
$("pair-form").addEventListener("change",setupChoice);
async function copyUnified(id,name,side=""){
 const kind=side?"pair_"+side:"pair",msg=side==="wifi"?"Скопирован ключ только Wi-Fi.":side==="lte"?"Скопирован ключ только LTE.":"Ключ скопирован.";
 clearExport();localMessage(id,"");const token=epoch;say("Получаем ключ…");let data;
 const task=post(side?"pair_export_"+side:"pair_export",{id}).then(d=>{if(typeof d.uri!=="string"||!d.uri.startsWith("obhodus://import/v1/"))throw Error("Получен некорректный ключ.");data=d.uri;return data});
 let direct=null;
 // ClipboardItem with a Promise preserves gesture on Safari; never writes when response is stale.
 if(navigator.clipboard?.write&&typeof ClipboardItem==="function"){
  try{direct=navigator.clipboard.write([new ClipboardItem({"text/plain":task.then(v=>{if(!active()||token!==epoch)throw Error("Отменено");return new Blob([v],{type:"text/plain"})})})]);direct.catch(()=>{})}catch(_){}
 }
 try{const v=await task;if(!active()||token!==epoch)return;
 if(direct){try{await direct;if(active()&&token===epoch)say(msg);return}catch(_){}}
 try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(v);if(active()&&token===epoch)say(msg)}
 catch(_){if(active()&&token===epoch){show(id,name,kind,v);selected(v)}}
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
 if(lteReady&&wantsWifi&&!wifiReady){
 a.classList.add("pair-recovery-actions");a.append(button("Копировать только LTE",()=>copyUnified(d.id,name,"lte"),"pair-wifi-only-btn"),button("QR только LTE",()=>qr(d.id,name,"pair_lte"),"pair-qr-btn"));return}
 if(wantsLTE&&l&&!l.confirmed&&!l.conflict){
 a.classList.add("pair-recovery-actions");
 const btn=button("Синхронизировать LTE",()=>syncLTE(d.id),"pair-sync-btn");
 btn.title="Подтвердить текущий список LTE-ключей. Новые ключи не создаются.";
 a.append(btn);
 if(wifiReady&&wantsWifi)a.append(button("Копировать только Wi-Fi",()=>copyUnified(d.id,name,"wifi"),"pair-wifi-only-btn"),button("QR только Wi-Fi",()=>qr(d.id,name,"pair_wifi"),"pair-qr-btn"));
 return}
 if(wifiReady&&wantsLTE&&wantsWifi){a.classList.add("pair-recovery-actions");a.append(button("Копировать только Wi-Fi",()=>copyUnified(d.id,name,"wifi"),"pair-wifi-only-btn"),button("QR только Wi-Fi",()=>qr(d.id,name,"pair_wifi"),"pair-qr-btn"));return}

}
window.addEventListener("pagehide",clearExport)
document.addEventListener("visibilitychange",()=>{if(document.hidden)clearExport()})
function focusNew(id){const c=[...$("pair-list").children].find(x=>x.dataset.uid===id);if(c){c.scrollIntoView({block:"nearest",behavior:"smooth"});c.focus({preventScroll:true})}}
function form(open){$("pair-form-card").hidden=!open;$("pair-open").hidden=open;if(open){$("pair-form").elements.name.focus();$("pair-form-card").scrollIntoView({block:"nearest"})}else document.dispatchEvent(new CustomEvent("pair-template-close"));setupChoice()}
$("pair-open").addEventListener("click",()=>{clearExport();newUser="";say("");form(true)});$("pair-cancel").addEventListener("click",()=>{if(!working){form(false);say("")}});$("pair-form").elements.owner.addEventListener("change",e=>{if(e.target.checked)$("pair-form").querySelector('[value="both"]').checked=true});$("pair-form").addEventListener("submit",async e=>{e.preventDefault();if(working)return;const f=e.target,name=f.elements.name.value,owner=f.elements.owner.checked,mode=owner?"both":f.elements.mode.value;if(mode!=="lte"&&state?.wifi?.ready&&!state?.wifi?.template){openSetup();say("Сначала один раз подтвердите профиль Wi-Fi. Имя пользователя сохранено в форме.");return}working=true;const submit=f.querySelector('[type=submit]');submit.disabled=true;submit.textContent="Создаём ключ…";$("pair-cancel").disabled=true;say("Создаём ключ…");try{const d=await post("pair_issue",{id:request,name,mode,owner:owner?"yes":"no"});request=newId();f.reset();form(false);if(active()){newUser=d.id;say("");await refresh();focusNew(d.id)}}catch(err){if(active()){say(err.message);await refresh()}}finally{working=false;submit.disabled=false;submit.textContent="Создать ключ";$("pair-cancel").disabled=false}});$("pair-refresh").addEventListener("click",refresh);$("pair-retry-list").addEventListener("click",refresh);const legacy=root.parentElement.querySelector(".legacy-access");if(legacy)$("pair-old-lte").append(legacy);
$("pair-legacy-revoke").addEventListener("click",async()=>{if(working)return;working=true;try{const d=await post("pair_legacy_preview");if(!active())return;if(!d.count){say("Старых LTE-ключей для отзыва нет.");return}if(!confirm("Отозвать "+d.count+" старых LTE-ключей? Новый доступ и ключ владельца останутся. Отменить это действие нельзя."))return;const r=await post("pair_legacy_revoke",{id:d.token});if(active()){say(r.message);await refresh()}}catch(e){if(active())say(e.message)}finally{working=false}});

let was=false;function visible(){if(active()){if(!requested)refresh();was=true}else if(was){was=false;requested=false;refreshEpoch++;listAbort?.abort();if($("pair-confirm").open)$("pair-confirm").close("cancel");clearExport();newUser="";cardMessages.clear();form(false);say("")}}new MutationObserver(visible).observe(document.documentElement,{attributes:true,attributeFilter:["data-active-screen"]});document.addEventListener("visibilitychange",visible);visible();
})();
/* PAIRED_USERS_END */
'''

CSS=r"""
:root[data-theme=light]{
 --ink:#191c19;--muted:#5e645e;--page:#f4f5f4;--surface:#fff;--tile:#f1f3f1;
 --edge:#e5e8e4;--lime:#d7ff3e;--good:#416400;--warn:#973c15;--focus:#3b5f05
}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;line-height:1.4;-webkit-text-size-adjust:100%}
main{padding-bottom:calc(110px + env(safe-area-inset-bottom))}
main [data-screen] .screen-title,.people-head h2.screen-title{font-size:clamp(21px,5.6vw,27px);font-weight:710;letter-spacing:-.04em;line-height:1.25;margin:8px 0 16px}
main [data-screen] section{border-radius:20px}
main [data-screen] section h2{letter-spacing:-.025em}
main [data-screen] small,main .muted{color:var(--muted)}
main [data-screen] p{line-height:1.45}
main :is(button,input,summary,a,textarea):focus-visible{outline:2px solid #446812;outline-offset:2px}
main :is(button,summary,a){touch-action:manipulation;-webkit-tap-highlight-color:transparent}
main :is(button,summary,a):active{opacity:.76}
#home [data-live].good,#home [data-live=state].good,#home [data-live=ktalk_state].good,main #awg-status.good{color:var(--good)}
#home .tile strong[data-live=user_count]{font-size:26px;letter-spacing:-.04em}
#dock .manager-nav a[aria-current]{color:#171b17}
#dock .manager-nav .nav-selection:before{background:var(--lime)}
#dock .manager-nav a{min-height:44px}
main .flow-core-detail-box{margin-top:5px}
main .flow-core-detail-box summary{min-height:44px;font-size:14px;color:var(--muted)}
main .flow-core-detail-box #flow-core-detail{font-size:13px;line-height:1.5;color:var(--muted)}
main #awg .awg-primary,#awg-template-section .awg-primary{background:var(--lime);border-color:var(--lime);color:var(--ink)}
#awg .awg-go{display:flex;align-items:center;justify-content:center;min-height:48px;color:var(--ink);font-weight:600;background:white;text-decoration:none;border-radius:16px}
main #awg section:has(>details:only-child){padding-block:5px}
main #awg button,main #awg-template-section button{font-size:15px;min-height:46px}
main #awg-template-section textarea{font-size:16px}
#paired-users{--danger:#a12729;--soft:#f1f3f1;--tone:#466300;margin-bottom:12px}
#paired-users *{min-width:0}
#paired-users :is(h2,p,small,label,summary){overflow-wrap:anywhere}
#paired-users :is(button,summary){min-height:44px;font:inherit;font-weight:550;font-size:14px;line-height:1.28;cursor:pointer}
#paired-users button{background:var(--soft);border:0;border-radius:13px;color:var(--ink);padding:10px 12px;display:flex;align-items:center;justify-content:center;gap:7px;white-space:normal}
#paired-users button svg{flex-shrink:0}
#paired-users button:disabled{opacity:.6;cursor:progress}
#paired-users .pair-primary,#pair-copy{background:var(--lime);color:var(--ink);font-weight:650}
#paired-users :is(.pair-secondary,.pair-primary){width:100%}
#paired-users .people-head{display:flex;align-items:center;justify-content:space-between;margin:9px 0 18px;gap:8px}
#paired-users .people-head h2{margin:0;display:flex;align-items:center;gap:9px}
#pair-count:not(:empty){border-radius:10px;background:#e6e9e5;font-size:13px;font-weight:600;line-height:24px;padding:0 8px;letter-spacing:normal;color:#4b5447}
#paired-users #pair-open{width:auto;flex-shrink:0;padding:0 16px;border-radius:15px;font-size:15px}
#paired-users .pair-card,#pair-form-card{position:relative;padding:16px;margin:0 0 12px;background:white;border:1px solid #e8ebe7;border-radius:21px;box-shadow:0 2px 3px #16290303;scroll-margin-block:14px 104px}
#paired-users .pair-initial{display:grid;place-items:center;position:absolute;top:16px;left:16px;width:44px;height:44px;border-radius:50%;font-size:18px;font-weight:640;background:#edf2e8;color:#354531}
#pair-list .pair-card:nth-child(3n+1) .pair-initial{background:#e8f7c5;color:#394b0a}
#pair-list .pair-card:nth-child(3n+2) .pair-initial{background:#ebeeff;color:#414965}
#paired-users .pair-card h2{margin:0 44px 4px 56px;font-size:18px;font-weight:650;line-height:1.26;letter-spacing:-.025em}
#paired-users .pair-card .pair-owner-label{font-size:12px;font-weight:500;letter-spacing:normal;color:var(--muted)}
#paired-users .pair-card .pair-summary{margin-left:56px;margin-right:33px;display:flex;flex-wrap:wrap;gap:3px 14px;align-items:center;min-height:18px}
#paired-users .pair-card small{display:block;color:var(--muted);font-size:13px;line-height:1.4}
#paired-users .pair-card .good{color:var(--tone)}
#paired-users .pair-summary small{display:flex;align-items:center;gap:6px;font-size:13px;font-weight:500}
#paired-users .pair-summary .good:before{content:"";width:7px;height:7px;border-radius:50%;background:#79a808;flex-shrink:0}
#paired-users .pair-card .warn,#paired-users .pair-warning,#pair-conflicts{color:#953d13}
#paired-users .pair-warning,#pair-conflicts{font-size:14px;line-height:1.45;border-radius:12px;background:#fff3e8;padding:10px 12px;margin:12px 0}
#paired-users .pair-steps{display:grid;gap:4px}
#paired-users .pair-steps .done{color:#485146}
#paired-users .pair-card[data-pending=yes] .warn{margin-left:56px;font-weight:600}
#paired-users .pair-card[data-pending=yes] h2{margin-right:0}
#paired-users .pair-card[data-pending=yes] .pair-initial{background:#fff1df;color:#874710}
#paired-users .pair-card[data-new=yes]{border-color:#a6c85a}
#paired-users .actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:10px 0 0}
#paired-users .actions button{width:100%;margin:0}
#paired-users .actions>:only-child,#paired-users .actions>:nth-child(3):last-child{grid-column:1/-1}
#paired-users .pair-key-actions{grid-template-columns:1.34fr 1fr;margin-top:15px}
#paired-users .pair-key-actions .pair-primary{background:var(--soft);font-weight:600}
#paired-users .pair-key-actions .pair-qr-btn{background:transparent;border:1px solid #dfe4de}
#paired-users .pair-key-actions.pair-recovery-actions{grid-template-columns:1fr}
#paired-users .pair-more{margin:0;padding:0}
#paired-users .pair-more>summary{display:grid;place-items:center;position:absolute;right:10px;top:14px;width:44px;height:44px;border-radius:50%;padding:0;color:#3e483d}
#paired-users .pair-more>summary svg{width:22px;height:22px}
#paired-users .pair-more>summary::after{display:none}
#paired-users .pair-more[open]>summary{background:var(--soft)}
#paired-users .pair-more[open]{margin-top:14px;border-top:1px solid var(--edge)}
#paired-users .pair-line{padding:14px 0 0}
#paired-users .pair-line+.pair-line{margin-top:14px;border-top:1px solid var(--edge)}
#paired-users .pair-line-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:4px}
#paired-users .pair-line-head b{font-size:15px}
#paired-users .pair-line-head small{text-align:right}
#paired-users .pair-card :is(.pair-danger,.pair-delete-user),#paired-users #pair-legacy-revoke{color:var(--danger);background:#fff0ef;margin-top:12px}
#paired-users .pair-owner-check{margin-top:8px;width:100%}
#paired-users .pair-owner-check,.pair-line+small{margin-top:12px}
#paired-users .pair-card-feedback:empty,#pair-feedback:empty,#pair-local-feedback:empty{display:none}
#pair-feedback:not(:empty){position:sticky;z-index:3;top:8px;background:#263022;color:white;border-radius:15px;padding:12px 14px;margin:0 0 12px;font-size:14px}
#pair-list[aria-busy=true]:empty:before,.pair-empty{display:block;text-align:center;padding:32px 16px;color:var(--muted);font-size:15px;background:#fff;border-radius:20px}
#pair-list[aria-busy=true]:empty:before{content:"Загружаем пользователей…"}
#pair-list[inert]{opacity:.55}
#paired-users #pair-retry-list{background:#fff;margin-bottom:12px}
#pair-form{display:grid;gap:14px}
#pair-form>label:first-child{display:grid;gap:7px}
#pair-form input[name=name]{width:100%;border:1px solid #dce1db;background:#f8f9f8;min-height:48px;font-size:16px;border-radius:13px}
#pair-form input[name=name]::placeholder{color:#6a716b}
#pair-form label,#pair-form legend{font-size:14px;font-weight:550}
#pair-form fieldset{margin:0;padding:0;border:0;display:grid;gap:6px}
#pair-form legend{padding:0;margin-bottom:7px}
#pair-form fieldset label,.pair-owner{display:flex;align-items:center;gap:9px;min-height:46px;border-radius:13px;padding:0 12px;border:1px solid var(--edge)}
#pair-form :is([type=radio],[type=checkbox]){width:19px;height:19px;accent-color:#547603;margin:0;flex-shrink:0}
#pair-form fieldset label:has(:checked){background:#f5fbdf;border-color:#acc73a}
#pair-form fieldset label:has(:disabled){opacity:.5}
#pair-form .pair-owner{border:none;padding-inline:0}
#pair-form #pair-setup{margin:0}
#paired-users #pair-template-open{margin-top:8px}
#paired-users #pair-cancel{background:none;margin-top:-8px}
#pair-form button[type=submit]{font-size:16px;min-height:48px}
#paired-users dialog{border:0;border-radius:23px;background:#fff;box-shadow:0 20px 70px #15200829;color:var(--ink);width:min(420px,calc(100% - 24px));padding:20px;max-height:90dvh;overflow-y:auto;overscroll-behavior:contain}
#paired-users dialog::backdrop{background:#161c16a8}
body:has(#paired-users dialog[open]){overflow:hidden}
#paired-users dialog h2{font-size:21px;letter-spacing:-.03em;line-height:1.25}
#paired-users dialog p{color:#555f56;font-size:14px}
#pair-confirm .confirm-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#paired-users #confirm-remove{background:#bc292a;color:white}
#pair-export textarea{width:100%;background:#f7f8f7;color:#2c3729;border:1px solid var(--edge);border-radius:12px;padding:10px;resize:vertical;font:15px ui-monospace,monospace;overflow-wrap:anywhere;margin-top:10px}
#paired-users #pair-copy{background:var(--lime)}
#pair-qr-image{width:min(100%,360px);height:auto;display:block;margin:10px auto;background:#fff;image-rendering:pixelated}
#paired-users #pair-close{margin-top:12px}
#pair-global-more{padding:0 16px;background:white;border:1px solid var(--edge);border-radius:18px}
#paired-users #pair-global-more>summary{min-height:54px;font-size:15px}
#pair-global-more details:not(.pair-more){border-top:1px solid var(--edge);margin-top:4px}
#pair-global-more #pair-refresh{margin:8px 0 12px}
#pair-global-more .pair-card:not(:has(.pair-initial)) h2{margin:0 0 6px}
#paired-users .pair-card-feedback,#pair-global-more p{font-size:14px;color:#535d52}
@media(max-width:365px){
 #paired-users .people-head h2{font-size:20px}
 #paired-users #pair-open{font-size:14px;padding:0 11px;gap:4px}
 #pair-count{display:none}
 #paired-users .pair-card,#pair-form-card{padding:13px}
 #paired-users .pair-initial{left:13px;top:13px}
 #paired-users .pair-more>summary{right:7px;top:12px}
 #paired-users .actions button{font-size:13px;padding:8px 4px;gap:5px}
 #paired-users .pair-owner-label{display:block}
 #paired-users .pair-line .actions{grid-template-columns:1fr}
 #paired-users .pair-more .pair-line-head{flex-wrap:wrap}
}
@media(min-width:740px){
 main{max-width:860px}
 main [data-screen]{padding-top:18px}
 #paired-users .people-head{margin-bottom:22px}
 #paired-users .pair-card{padding:22px 18px}
 #paired-users .pair-card:not([data-pending]):has(.pair-key-actions)>h2,#paired-users .pair-card:not([data-pending]):has(.pair-key-actions)>.pair-summary{margin-right:355px}
 #paired-users .pair-card .pair-initial{top:22px;left:18px}
 #paired-users .pair-card .pair-more>summary{top:22px;right:14px}
 #paired-users .pair-card>.pair-key-actions{position:absolute;top:22px;right:69px;width:285px;margin:0}
 #paired-users .pair-card>.pair-key-actions.pair-recovery-actions{position:static;width:auto;margin-top:14px;grid-template-columns:1fr 1fr}
 #paired-users .pair-line .actions{display:flex;gap:9px}
 #paired-users .pair-line .actions button{flex:1}
 #pair-form fieldset{grid-template-columns:1fr 1fr 1fr}
 #pair-form-card{padding:22px}
 #pair-form fieldset label{justify-content:center}
 #paired-users .pair-initial{top:22px}
 main #paired-users .pair-card:has(.pair-initial){min-height:90px}
 #paired-users .pair-card[data-pending=yes]{padding-right:235px;min-height:118px}
 #paired-users .pair-card[data-pending=yes] button{position:absolute;right:18px;top:20px;width:195px;margin-top:0}
 #paired-users .pair-card[data-pending=yes] p{margin-left:56px}
 #paired-users .pair-card[data-pending=yes] .pair-warning{margin-bottom:0;margin-left:56px}
 #paired-users .pair-card>.pair-more[open]{margin-top:22px}
}
"""
