"""Rule-based analysis of a post: is it an order for my services, who is the
contact, is it stale, is it an exchange/spam/competitor ad.

Pure functions, no I/O. The AI module (respond.py) never decides relevance;
it only polishes the reply text.
"""
from __future__ import annotations

import hashlib
import re
import time

from .models import Contact, Incoming, Verdict


def normalize(text: str) -> str:
    return (text or "").lower().replace("ё", "е")


def _rx(pattern: str) -> re.Pattern:
    return re.compile(r"(?<![а-яa-z0-9])(?:" + pattern + ")", re.I | re.U)


SERVICE_RX = {
    "logo": _rx(r"логотип|лого(?![а-яa-z])"),
    "branding": _rx(r"брендинг|фирменн\w*\s+стил|айдентик|бренд-?бук|ребрендинг|фирстил"),
    "web": _rx(r"сайт|лендинг|landing|tilda|тильд|интернет-?магазин|верстк|веб-?дизайн|web-?дизайн|wordpress|вордпресс|одностраничник|ui/?ux|ux/?ui"),
    "presentation": _rx(r"презентац|pitch-?deck|питч-?дек|powerpoint|keynote|пауэр-?поинт"),
    "ads": _rx(r"баннер|креатив|полиграф|буклет|визитк|листовк|флаер|флайер|плакат|афиш|рекламн\w*\s+(?:материал|макет)|наружн\w*\s+реклам"),
    "social": _rx(r"оформлен\w*\s+(?:соцсет|канал|профил|аккаунт|групп|сообществ|инстаграм|instagram|telegram|телеграм)|дизайн\w*\s+(?:для|в)\s+(?:соцсет|инстаграм|instagram|телеграм|telegram|вк)|сторис|stories|карусел|обложк|шаблон\w*\s+(?:для\s+)?(?:сторис|соцсет|постов|инстаграм|instagram)"),
    "marketing": _rx(r"маркетолог|маркетинг|таргет|smm|смм|контекстн\w*\s+реклам|продвижени|воронк|seo|контент-?план|яндекс\.?директ|директолог"),
    "packaging": _rx(r"упаковк|этикетк"),
    "design": _rx(r"дизайн|фотошоп|photoshop|figma|фигма|иллюстрац|инфографик|illustrator|coreldraw"),
    "ai": _rx(r"нейросет|chat-?gpt|чат-?gpt|gpt|искусственн\w*\s+интеллект|midjourney|миджорни|stable\s+diffusion|промпт|llm|ии-?(?:агент|бот|ассистент)"),
    "automation": _rx(r"автоматизац|crm|срм|n8n|make\.com|zapier|чат-?бот|телеграм-?бот|telegram-?бот|бот\s+для|интеграци\w*\s+(?:amo|амо|bitrix|битрикс|api|crm)|парсер|парсинг|amocrm|битрикс"),
    "tools": _rx(r"мини-?апп|mini\s*app|веб-?приложен|разработк\w*\s+(?:приложен|инструмент|сервис|бот)|приложени\w*\s+(?:для|под)|скрипт"),
}

WORDPRESS_RX = _rx(r"wordpress|word\s*press|ворд\s*пресс")
MARKETPLACE_CARD_RX = _rx(r"карточ\w*[^.!?\n]{0,60}(?:маркетплейс\w*|wildberries|ozon|вайлдберриз|озон|\bвб\b|\bwb\b)|(?:wildberries|ozon|вайлдберриз|озон|маркетплейс\w*)[^.!?\n]{0,60}карточ\w*")

OFFTOPIC_RX = _rx(r"интерьер|ландшафт|ногт|маникюр|одежд|обув|ювелир|тату|татуировк|мебел|ремонт|архитект|штор|причес")

EXCHANGE_RX = re.compile(
    r"fl\.ru|kwork|workzilla|work-zilla|freelance\.ru|freelance\.habr|habr\.freelance|profi\.ru|"
    r"youdo|you\.do|upwork|fiverr|freelancehunt|weblancer|avito\.ru|авито|"
    r"оплат\w*\s+(?:за\s+)?(?:доступ|контакт)|платн\w*\s+(?:доступ|подписк)|купить\s+(?:доступ|контакт)|"
    r"доступ\s+к\s+контакт|конкурс|регистрац\w*\s+на\s+(?:бирже|площадке|платформе)|"
    r"откликнуться\s+на\s+(?:бирже|площадке|сайте)|на\s+бирже|подробност\w*\s+на\s+(?:сайте|бирже)",
    re.I | re.U)

SPAM_RX = _rx(r"заработок|заработать|без\s+вложений|пассивн\w*\s+доход|казино|ставк\w*\s+на\s+спорт|"
              r"крипт\w*\s+(?:сигнал|арбитраж)|млм|сетево\w*\s+маркетинг|быстрые\s+деньги|"
              r"гарантированн\w*\s+доход|продам|куплю")

PROVIDER_RX = _rx(r"предлагаю|предлагаем|оказываю|оказываем|мои\s+услуги|наши\s+услуги|"
                  r"мо[её]\s+портфолио|наше\s+портфолио|"
                  r"я\s+(?:дизайнер|маркетолог|разработчик|веб|график|фрилансер|специалист)|"
                  r"возьму\s+(?:заказ|проект)|возьмусь|беру\s+(?:заказ|проект|в\s+работу)|"
                  r"ищу\s+(?:заказ|клиент|проект)|открыт\w*\s+к\s+(?:заказ|предложен)|"
                  r"#резюме|#услуги|#портфолио|помогу|скидк|прайс|цены\s+от|стоимость\s+от")

SEEKER_RX = _rx(r"нужен|нужна|нужно|нужны|ищу|ищем|ищется|требуется|требуются|"
                r"надо(?![а-яa-z])|кто\s+(?:сможет|сделает|может|возьмется|возьмется|поможет)|"
                r"посоветуйте|закажу|хочу\s+заказать|готов\w*\s+(?:оплатить|заплатить)|"
                r"бюджет|оплата|заказ(?![а-яa-z])|#заказ|#ищу|#вакансия|вакансия|задач[аи]|"
                r"заказчик|подработк|разработать|отрисовать|нарисовать|сделать|сделайте")

DIGEST_RX = _rx(r"нужен|нужна|ищу|ищем|требуется")

_USERNAME_RX = re.compile(r"(?<![\w@/])@([A-Za-z][A-Za-z0-9_]{4,31})(?![A-Za-z0-9_])")
_TME_RX = re.compile(r"(?:https?://)?(?:t|telegram)\.me/([A-Za-z][A-Za-z0-9_]{4,31})(?![A-Za-z0-9_])", re.I)
_IGNORE_NAMES = {"telegram", "joinchat", "username", "durov"}

_MONEY_RX = re.compile(
    r"(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:\s*[-–—]\s*(\d{1,3}(?:[ \u00a0]\d{3})+|\d+))?\s*"
    r"(тыс\w*|к|₽|руб\w*|р)(?![а-яa-z])", re.I | re.U)
_URL_RX = re.compile(r"https?://\S+|t\.me/\S+|www\.\S+", re.I)


def _num(s: str) -> int:
    return int(re.sub(r"[ \u00a0]", "", s))


def parse_budget(t: str) -> int | None:
    """Largest ruble amount mentioned (k / тыс = x1000). None if unknown."""
    best = None
    for m in _MONEY_RX.finditer(t):
        unit = m.group(3).lower()
        mult = 1000 if (unit.startswith("тыс") or unit == "к") else 1
        for g in (m.group(1), m.group(2)):
            if g:
                try:
                    val = _num(g) * mult
                except ValueError:
                    continue
                if 100 <= val <= 50_000_000:
                    best = max(best or 0, val)
    return best


def extract_contact(inc: Incoming) -> tuple[Contact, bool]:
    """Returns (contact, only_bots_found)."""
    names: list[str] = []
    bots: list[str] = []
    seen: set[str] = set()
    own = (inc.channel_username or "").lower()
    for chunk in [inc.text or ""] + list(inc.links or []):
        for rx in (_USERNAME_RX, _TME_RX):
            for m in rx.finditer(chunk):
                n = m.group(1)
                low = n.lower()
                if low in seen or low == own or low in _IGNORE_NAMES:
                    continue
                seen.add(low)
                (bots if low.endswith("bot") else names).append(n)
    if names:
        c = Contact(kind="username", username=names[0], ambiguous=len(names) > 1)
        if inc.author_user_id and inc.author_username.lower() == names[0].lower():
            c.user_id, c.access_hash = inc.author_user_id, inc.author_access_hash
        return c, False
    if inc.author_user_id:
        return Contact(kind="user", username=inc.author_username or "",
                       user_id=inc.author_user_id, access_hash=inc.author_access_hash), False
    return Contact(), bool(bots)


def dedupe_key(text: str, contact: Contact) -> str:
    """Same ad re-posted in several channels -> same key (text + contact)."""
    t = normalize(_URL_RX.sub(" ", text or ""))
    t = re.sub(r"[^\w]+", " ", t, flags=re.U).strip()[:600]
    who = contact.keys()[0] if contact.keys() else ""
    # Stable 0.1.5 database fingerprint for duplicate suppression only.
    return hashlib.sha1((t + "|" + who).encode("utf-8"),usedforsecurity=False).hexdigest()


def _reject(v: Verdict, reason: str) -> Verdict:
    v.relevant = False
    v.reason = reason
    return v


def analyze(inc: Incoming, f, now: float | None = None) -> Verdict:
    """f: config.Filters (services, stop_words, min_budget, allow_unknown_budget, max_age_minutes)."""
    now = now or time.time()
    v = Verdict()
    t = normalize(inc.text)
    if len(t.strip()) < 15:
        return _reject(v, "слишком короткое сообщение")

    for w in f.stop_words:
        w = normalize(w).strip()
        if w and w in t:
            return _reject(v, f"стоп-слово «{w}»")
    if EXCHANGE_RX.search(t):
        return _reject(v, "биржа, конкурс или платный доступ")
    if SPAM_RX.search(t):
        return _reject(v, "похоже на спам")
    if WORDPRESS_RX.search(t):
        return _reject(v, "WordPress не входит в мои услуги")
    if MARKETPLACE_CARD_RX.search(t):
        return _reject(v, "карточки товаров не входят в мои услуги")

    # Explicit provider tag combined with first-person project seeking.
    # A buyer saying "помогу с материалами" is still a valid lead.
    if (re.search(r"(?:^|\s)#помогу(?=\s|[.,!?:;]|$)", t)
            and re.search(r"(?:в поиске (?:новых )?проектов|ищу (?:новые )?проекты|открыт[аы]? к новым проектам)", t)):
        return _reject(v, "самореклама исполнителя")

    providers = {m.group(0) for m in PROVIDER_RX.finditer(t)}
    masked = PROVIDER_RX.sub(" ", t)
    seekers = {m.group(0) for m in SEEKER_RX.finditer(masked)}
    if len(providers) >= 2 or (providers and not seekers):
        return _reject(v, "исполнитель предлагает услуги, а не ищет заказчика")

    found = [k for k, rx in SERVICE_RX.items() if rx.search(t)]
    specific = [k for k in found if k != "design"]
    if not specific and "design" in found and OFFTOPIC_RX.search(t):
        return _reject(v, "дизайн не по моему профилю")
    enabled = set(f.services)
    matched = [k for k in found if k in enabled]
    if not matched:
        return _reject(v, "нет подходящей услуги")

    budget = parse_budget(t)
    if not seekers and budget is None:
        return _reject(v, "не похоже на заявку")
    if f.min_budget and budget is not None and budget < f.min_budget:
        return _reject(v, f"бюджет {budget} ₽ ниже минимума")
    if f.min_budget and budget is None and not f.allow_unknown_budget:
        return _reject(v, "бюджет не указан")

    contact, only_bots = extract_contact(inc)
    age = now - inc.posted_at if inc.posted_at else 0
    expired = age > f.max_age_minutes * 60

    v.relevant = True
    v.services = matched
    v.contact = contact
    v.budget = budget
    v.expired = expired
    v.reasons.append("Ищут исполнителя" if seekers else "Заявка без явного запроса")
    if only_bots:
        v.reasons.append("Контакт — бот, написать напрямую нельзя")

    clean = (
        bool(seekers) and not providers
        and any(k in enabled for k in specific)
        and contact.usable() and not contact.ambiguous
        and not expired
        and 25 <= len(t) <= 1200
        and len(DIGEST_RX.findall(t)) <= 3
    )
    if clean:
        v.confidence = "high"
    elif contact.usable():
        v.confidence = "medium" if seekers else "low"
    else:
        v.confidence = "low"
    if contact.ambiguous:
        v.reasons.append("В тексте несколько контактов")
    return v
