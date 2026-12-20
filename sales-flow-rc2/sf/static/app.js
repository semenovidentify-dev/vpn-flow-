"use strict";
const root = document.getElementById("app");
let S = null, view = "home", lastKey = "", cache = {};

/* ---------- helpers ---------- */
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value" || k === "checked") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(c));
  return el;
}
async function api(path, method = "GET", body) {
  const r = await fetch(path, { method, headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Что-то пошло не так");
  return j;
}
let toastT;
function toast(msg, bad) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.className = "show" + (bad ? " bad" : "");
  clearTimeout(toastT); toastT = setTimeout(() => (t.className = ""), 3500);
}
async function act(fn) { try { await fn(); await refresh(true); } catch (e) { toast(e.message, true); } }
function ask(text, ok) {
  const d = document.getElementById("confirm");
  document.getElementById("confirm-text").textContent = text;
  document.getElementById("confirm-ok").textContent = ok;
  return new Promise(res => { d.onclose = () => res(d.returnValue === "yes"); d.showModal(); });
}
const el = id => document.getElementById(id);

/* ---------- state ---------- */
async function refresh(force) {
  try { S = await api("/api/state"); } catch (e) { return; }
  const busy = root.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  const key = view === "settings" ? "settings" : JSON.stringify(S) + view;
  if ((key !== lastKey || force) && (!busy || force)) { lastKey = key; render(); }
}
setInterval(() => document.hidden || refresh(), 2500);

const MODES = { search: ["Только поиск", "Заявки приходят в вашу группу. Отклики не отправляются."],
  approve: ["Согласование", "Я готовлю отклик, он уходит после вашего подтверждения в группе."],
  auto: ["Автоматически", "Подходящие заявки получают отклик сразу. Неуверенные — на согласование."] };

function needsWizard() {
  return ["need_login", "qr_wait", "need_password", "no_api"].includes(S.telegram.state) ||
    !S.setup.bot || !S.setup.chat || !S.setup.sources;
}

function render() {
  const nav = h("nav", { class: "nav", "aria-label": "Разделы" },
    [["home", "Главная"], ["sources", "Источники"], ["settings", "Настройки"]].map(([k, t]) =>
      h("button", { "aria-current": view === k ? "page" : false, onclick: () => { view = k; lastKey = ""; render(); } }, t)));
  root.replaceChildren(h("div", { class: "top" }, h("h1", {}, "Sales Flow"), nav),
    view === "home" ? (needsWizard() ? wizard() : home()) : view === "sources" ? sources() : settings());
  if (view === "sources") loadCatalog();
  if (view === "settings") loadSettings();
  if (el("chat-list")) loadChats();
}

/* ---------- home ---------- */
function home() {
  const tg = S.telegram.state, online = tg === "online";
  const live = S.running && online;
  const title = !S.running ? "Менеджер остановлен" : online ? "Менеджер работает" : "Нет связи с Telegram";
  const sub = !S.running ? "Нажмите «Запустить», когда будете готовы."
    : online ? MODES[S.mode][0] : "Заявки не потеряются: догоню, как только связь вернётся.";
  const dotc = !S.running ? "" : online ? "ok" : "wait";
  const c = S.counts;
  return h("div", { class: "stack" },
    !online && S.running && h("div", { class: "banner" }, "Telegram сейчас недоступен. Приложение переподключится само."),
    h("div", { class: "hero" },
      h("p", {}, h("span", { class: "dot " + dotc }), h("b", {}, title)),
      h("p", { class: "muted small" }, sub),
      h("button", { class: "go" + (S.running ? " on" : "") + (live ? " live" : ""),
        onclick: () => act(() => api("/api/engine", "POST", { running: !S.running })) }, S.running ? "Остановить" : "Запустить")),
    h("div", { class: "card stats" },
      h("div", { class: "stat" }, h("b", {}, c.today.found), h("span", { class: "muted small" }, "заказов сегодня"),
        h("div", { class: "muted small" }, `всего ${c.total.found}`)),
      h("div", { class: "stat" }, h("b", {}, c.today.sent), h("span", { class: "muted small" }, "откликов сегодня"),
        h("div", { class: "muted small" }, `всего ${c.total.sent}` + (c.total.pending ? ` · ждут вас: ${c.total.pending}` : "")))),
    h("div", { class: "card" }, h("h2", {}, "Режим"),
      h("div", { class: "seg", role: "group", "aria-label": "Режим работы" }, Object.entries(MODES).map(([k, [t]]) =>
        h("button", { "aria-pressed": S.mode === k, onclick: () => setMode(k) }, t))),
      h("p", { class: "muted small", style: "margin-top:8px" }, MODES[S.mode][1])),
    h("div", { class: "card" }, h("h2", {}, "Источники"),
      S.sources.map(s => h("div", { class: "row", style: "padding:4px 0" },
        h("span", { class: "dot " + ({ ok: "ok", wait: "wait", off: "" }[s.status]) }), h("span", { class: "grow" }, s.title),
        h("span", { class: "muted small" }, { ok: "работает", wait: "ожидает связи", off: "выключен" }[s.status])))));
}
async function setMode(m) {
  if (m === S.mode) return;
  if (m === "auto" && !(await ask("Приложение будет само писать заказчикам от вашего имени. Telegram может ограничить аккаунт, если писать незнакомым слишком часто. Включить?", "Включить"))) return;
  act(() => api("/api/mode", "POST", { mode: m }));
}

/* ---------- first run ---------- */
function wizard() {
  const t = S.telegram, b = S.bot;
  const step = (done, n, title, ...body) => h("div", { class: "card step" },
    h("div", { class: "mark" + (done ? " done" : "") }, done ? "✓" : n), h("div", { class: "grow stack" }, h("h2", {}, title), body));
  const tgOk = t.state === "online";
  return h("div", {},
    h("p", { class: "muted", style: "margin-bottom:12px" }, "Три шага — и менеджер начнёт работать сам."),
    step(tgOk, 1, tgOk ? `Вы вошли: ${t.user}` : "Войти в Telegram", tgOk ? null : telegramLogin()),
    step(S.setup.bot && S.setup.chat, 2, "Бот для уведомлений", botSetup()),
    step(S.setup.sources, 3, "Источники заказов", h("p", { class: "muted small" }, "Вставьте ссылку на канал или выберите группу из своих чатов."),
      addSource(), S.sources.map(s => h("p", { class: "small" }, "✓ " + s.title))));
}
function telegramLogin() {
  const t = S.telegram;
  if (t.state === "no_api") return h("div", { class: "stack" },
    h("p", { class: "small" }, "Нужны ключи Telegram API — один раз. Получите их на my.telegram.org (API development tools) и вставьте сюда. Они хранятся только на этом Mac."),
    h("input", { type: "text", id: "api-id", placeholder: "api_id (число)", autocomplete: "off" }),
    h("input", { type: "password", id: "api-hash", placeholder: "api_hash (32 символа)", autocomplete: "off" }),
    h("button", { class: "btn primary", onclick: () => act(() => api("/api/telegram/api", "POST", { api_id: el("api-id").value, api_hash: el("api-hash").value })) }, "Сохранить"));
  if (t.state === "qr_wait") return h("div", {},
    h("img", { class: "qr", alt: "QR-код для входа в Telegram", src: "/api/telegram/qr.svg?v=" + t.qr_rev }),
    h("p", { class: "muted small" }, "На телефоне: Telegram → Настройки → Устройства → Подключить устройство, и наведите камеру."));
  if (t.state === "need_password") return h("div", { class: "stack" },
    h("p", { class: "small" }, "Нужен облачный пароль Telegram (двухэтапная проверка)."),
    h("input", { type: "password", id: "tg-pw", placeholder: "Пароль", autocomplete: "off" }),
    t.error && h("p", { class: "err small" }, t.error),
    h("button", { class: "btn primary", onclick: () => act(() => api("/api/telegram/password", "POST", { password: el("tg-pw").value })) }, "Подтвердить"));
  if (t.state === "need_login") return h("div", { class: "stack" }, t.error && h("p", { class: "err small" }, t.error),
    h("button", { class: "btn primary", onclick: () => act(() => api("/api/telegram/login", "POST")) }, "Войти в Telegram"));
  return h("p", { class: "muted small" }, "Подключаюсь…");
}
function botSetup() {
  const b = S.bot;
  if (!b.has_token || !b.username) return h("div", { class: "stack" },
    h("p", { class: "muted small" }, "Вставьте токен вашего бота (его выдаёт @BotFather). Токен хранится только на этом Mac."),
    h("input", { type: "password", id: "bot-token", placeholder: "123456789:AA…", autocomplete: "off" }),
    h("button", { class: "btn primary", onclick: () => act(async () => { const r = await api("/api/bot/token", "POST", { token: el("bot-token").value }); toast("Бот @" + r.username + " подключён"); }) }, "Подключить"));
  if (!b.chat_selected) return h("div", { class: "stack" },
    h("p", { class: "small" }, `Бот @${b.username} подключён. Теперь выберите группу.`),
    h("p", { class: "muted small" }, "Напишите в нужной группе команду /start — она появится здесь."),
    h("div", { id: "chat-list", class: "stack" }), h("button", { class: "btn", onclick: loadChats }, "Обновить список"));
  return h("div", { class: "stack" }, h("p", { class: "small" }, `✓ Группа: ${b.chat_title}`));
}
async function loadChats() {
  const box = el("chat-list"); if (!box) return;
  const { chats } = await api("/api/bot/chats");
  box.replaceChildren(...(chats.length ? chats.map(c => h("button", { class: "btn", onclick: () => act(() => api("/api/bot/chat", "POST", { chat_id: c.id })) }, c.title || "Без названия"))
    : [h("p", { class: "muted small" }, "Пока ничего не нашёл.")]));
}
function addSource() {
  return h("div", { class: "stack" },
    h("div", { class: "row" }, h("input", { type: "text", id: "src-link", placeholder: "https://t.me/название", autocomplete: "off" }),
      h("button", { class: "btn primary", onclick: () => act(async () => { const r = await api("/api/sources", "POST", { link: el("src-link").value }); toast("Подключено: " + r.title); }) }, "Добавить")),
    h("button", { class: "btn", onclick: openSourceDialogs }, "Выбрать из моих групп и каналов"));
}
async function openSourceDialogs() {
  if (el("source-dialog")) return;
  const list = h("div", { class: "stack", style: "max-height:48vh;overflow-y:auto;" }, h("p", { class: "muted" }, "Загрузка…"));
  const search = h("input", { type: "search", placeholder: "Поиск по названию", autocomplete: "off", "aria-label": "Поиск по названию" });
  let available = [], loaded = false, adding = false;
  const dlg = h("dialog", { id: "source-dialog", style: "width:min(92vw,480px);max-height:85vh;" },
    h("div", { class: "stack" },
      h("h2", {}, "Мои группы и каналы"),
      h("p", { class: "muted small" }, "Выбирайте только источники, правила которых разрешают перенос заявок. Чаты с запретом пересылки не показываются."),
      search, list,
      h("button", { class: "btn", onclick: () => dlg.close() }, "Закрыть")));
  dlg.addEventListener("close", () => dlg.remove(), { once: true });
  function show() {
    if (!loaded || adding) return;
    const q = search.value.trim().toLocaleLowerCase("ru");
    const rows = available.filter(c => c.title.toLocaleLowerCase("ru").includes(q));
    list.replaceChildren(...(rows.length ? rows.map(c => h("button", { class: "btn", onclick: async () => {
      if (adding) return;
      adding = true;
      for (const button of list.querySelectorAll("button")) button.disabled = true;
      try {
        const r = await api("/api/sources", "POST", { chat_id: c.chat_id });
        if (dlg.open) dlg.close();
        toast("Подключено: " + r.title);
        await refresh(true);
      } catch (e) {
        if (dlg.open) {
          adding = false;
          show();
          list.prepend(h("p", { class: "err small" }, e.message));
        }
      }
    } }, c.title + (c.kind === "channel" ? " · канал" : " · группа")))
      : [h("p", { class: "muted small" }, q ? "Нет совпадений" : "Нет доступных источников. Вступите в нужную группу в Telegram.")]));
  }
  search.addEventListener("input", show);
  document.body.append(dlg);
  dlg.showModal();
  try {
    const { chats } = await api("/api/source-dialogs");
    if (!dlg.open) return;
    available = chats;
    loaded = true;
    show();
  } catch (e) {
    if (dlg.open) list.replaceChildren(h("p", { class: "err small" }, e.message));
  }
}

/* ---------- sources ---------- */
function sources() { return h("div", { class: "stack", id: "sources-view" }, h("p", { class: "muted" }, "Загрузка…")); }
async function loadCatalog() {
  const box = el("sources-view"); if (!box) return;
  const d = await api("/api/catalog");
  box.replaceChildren(...d.providers.map(p => {
    const real = p.status === "available";
    return h("div", { class: "card stack" },
      h("div", { class: "row between" }, h("h2", {}, p.name),
        h("span", { class: "small " + (real ? "" : "muted") }, real ? "доступно" : "пока не подключается")),
      h("p", { class: "muted small" }, p.note),
      real ? [addSource(), d.sources.map(s => h("div", { class: "row" },
        h("span", { class: "dot " + ({ ok: "ok", wait: "wait", off: "" }[s.status]) }), h("span", { class: "grow" }, s.title),
        h("label", { class: "switch", title: "Включить или выключить" }, h("input", { type: "checkbox", checked: s.enabled, onchange: () => act(() => api(`/api/sources/${s.id}/toggle`, "POST")) }), h("i")),
        h("button", { class: "btn danger", onclick: () => act(() => api(`/api/sources/${s.id}`, "DELETE")) }, "Убрать")))]
        : h("button", { class: "btn", disabled: true }, "Подключить"));
  }));
}

/* ---------- settings ---------- */
function settings() { return h("div", { class: "stack", id: "settings-view" }, h("p", { class: "muted" }, "Загрузка…")); }
async function loadSettings() {
  const box = el("settings-view"); if (!box) return;
  const s = await api("/api/settings");
  const f = (id, label, node) => h("label", { class: "field" }, h("span", {}, label), node);
  const chk = (id, label, v) => h("label", { class: "check" }, h("input", { type: "checkbox", id, checked: v }), label);
  box.replaceChildren(
    h("div", { class: "card stack" }, h("h2", {}, "Мои услуги"),
      h("div", {}, Object.entries(s.service_labels).map(([k, t]) => chk("svc-" + k, t, s.filters.services.includes(k))))),
    h("div", { class: "card stack" }, h("h2", {}, "Фильтры"),
      f("", "Стоп-слова (по одному в строке)", h("textarea", { id: "stop" }, s.filters.stop_words.join("\n"))),
      h("div", { class: "grid2" },
        f("", "Минимальный бюджет, ₽", h("input", { type: "number", id: "minb", min: 0, value: s.filters.min_budget })),
        f("", "Заявка актуальна, минут", h("input", { type: "number", id: "age", min: 5, value: s.filters.max_age_minutes }))),
      chk("unk", "Брать заявки без указанного бюджета", s.filters.allow_unknown_budget)),
    h("div", { class: "card stack" }, h("h2", {}, "Портфолио и отклик"),
      f("", "Как подписываться", h("input", { type: "text", id: "pname", value: s.profile.name, placeholder: "Имя" })),
      f("", "Ссылка на портфолио", h("input", { type: "url", id: "purl", value: s.profile.portfolio_url, placeholder: "https://t.me/…" })),
      f("", "Свой текст отклика (необязательно)", h("textarea", { id: "ptpl", placeholder: "Пусто — стандартный короткий текст" }, s.profile.template)),
      h("p", { class: "muted small" }, "Подстановки: {greeting} {task} {portfolio_part} {signature}. Цены, сроки и гарантии приложение за вас не придумывает.")),
    h("div", { class: "card stack" }, h("h2", {}, "Уведомления в группе"),
      chk("n-leads", "Новые заказы", s.notify.leads), chk("n-sent", "Отправленные отклики", s.notify.sent), chk("n-prob", "Проблемы с подключением", s.notify.problems)),
    h("div", { class: "card" }, chk("auto-start", "Запускать при входе в macOS", s.autostart)),
    h("button", { class: "btn primary", onclick: () => saveSettings(s) }, "Сохранить"),
    h("details", { class: "card stack" }, h("summary", {}, "Дополнительно"),
      h("div", { class: "grid2" },
        f("", "Откликов в час, не больше", h("input", { type: "number", id: "l-hour", min: 1, max: 30, value: s.limits.max_per_hour })),
        f("", "Пауза между откликами, с", h("input", { type: "number", id: "l-gap", min: 5, max: 600, value: s.limits.min_gap_seconds }))),
      f("", "Не писать одному человеку повторно, дней", h("input", { type: "number", id: "l-cool", min: 1, max: 365, value: s.limits.recipient_cooldown_days })),
      h("h2", { style: "margin-top:12px" }, "ИИ для текста отклика"),
      h("p", { class: "muted small" }, "Выключен по умолчанию. Если включить, текст заявки уходит выбранному провайдеру. Подойдёт любой сервис с OpenAI-совместимым API."),
      chk("ai-on", "Улучшать текст отклика с помощью ИИ", s.ai.enabled),
      f("", "Адрес API", h("input", { type: "text", id: "ai-url", value: s.ai.base_url, placeholder: "https://…/v1" })),
      f("", "Модель", h("input", { type: "text", id: "ai-model", value: s.ai.model })),
      f("", "Ключ API" + (s.has_ai_key ? " (сохранён)" : ""), h("input", { type: "password", id: "ai-key", autocomplete: "off" })),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: showDiag }, "Показать диагностику"),
        h("button", { class: "btn danger", onclick: () => act(() => api("/api/telegram/logout", "POST")) }, "Выйти из Telegram"),
        h("button", { class: "btn danger", onclick: async () => { if (await ask("Остановить фоновую службу полностью? Мониторинг прекратится, пока вы снова не откроете приложение.", "Остановить")) api("/api/quit", "POST").catch(() => {}); } }, "Остановить службу")),
      h("pre", { id: "diag", hidden: true })));
}
async function saveSettings(s) {
  const v = id => el(id).value, c = id => el(id).checked;
  const patch = {
    profile: { name: v("pname"), portfolio_url: v("purl"), template: v("ptpl") },
    filters: { services: Object.keys(s.service_labels).filter(k => c("svc-" + k)), stop_words: v("stop").split("\n"),
      min_budget: v("minb"), max_age_minutes: v("age"), allow_unknown_budget: c("unk") },
    limits: { max_per_hour: v("l-hour"), min_gap_seconds: v("l-gap"), recipient_cooldown_days: v("l-cool") },
    notify: { leads: c("n-leads"), sent: c("n-sent"), problems: c("n-prob") },
    ai: { enabled: c("ai-on"), base_url: v("ai-url"), model: v("ai-model") },
    autostart: c("auto-start") };
  if (v("ai-key").trim()) patch.ai_api_key = v("ai-key");
  act(async () => { await api("/api/settings", "PUT", patch); toast("Сохранено"); });
}
async function showDiag() {
  const d = await api("/api/diagnostics"), box = el("diag"); box.hidden = false;
  const L = d.latency_seconds, fmt = x => x.n ? `p50 ${x.p50} с, p95 ${x.p95} с (n=${x.n})` : "нет данных";
  box.textContent = [`Версия ${d.version}, работает ${d.uptime_s} с`, `Память: ${d.rss_mb} МБ, CPU в среднем: ${d.cpu_avg_percent}%`, "",
    "Публикация → обнаружение: " + fmt(L.publish_to_detect), "Анализ: " + fmt(L.analyze), "Уведомление: " + fmt(L.notify),
    "Отправка → подтверждение: " + fmt(L.send_and_confirm), "Публикация → подтверждение: " + fmt(L.publish_to_confirmed), "",
    ...d.events.map(e => new Date(e.ts * 1000).toLocaleTimeString() + " " + e.kind + " " + e.detail)].join("\n");
}

refresh(true);
