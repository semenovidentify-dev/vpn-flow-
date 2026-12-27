"""Pure lead policy. No runtime model, phone lookup, link fetching or prompt execution."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from sf import analyze as base
from sf.models import SERVICE_LABELS, Verdict

# The only copy allowed in a generated message is this reviewed vocabulary.
COPY = {
    'logo': ('логотипу', 'Как называется проект и где логотип будет использоваться в первую очередь?'),
    'branding': ('фирменному стилю', 'Что уже есть у бренда и какие носители нужны для первого этапа?'),
    'design': ('дизайну', 'Для какой площадки нужны макеты и есть ли примеры по стилю?'),
    'ads': ('рекламным макетам', 'Где будут показываться креативы и какие нужны форматы?'),
    'social': ('оформлению соцсетей', 'Для какой площадки и каких рубрик нужны шаблоны?'),
    'packaging': ('упаковке', 'Есть ли развёртка от типографии и сколько вариантов нужно?'),
    'presentation': ('презентации', 'Для кого она и есть ли уже структура по слайдам?'),
    'marketing': ('продвижению', 'Какая цель на первом месте и откуда сейчас приходят заявки?'),
    'web': ('сайту', 'Что посетитель должен сделать на сайте и есть ли готовые материалы?'),
    'automation': ('автоматизации', 'Как сейчас идёт процесс и какой шаг занимает больше всего времени?'),
    'integration': ('интеграции', 'Что должно запускать передачу данных и куда они должны попасть?'),
    'tools': ('разработке инструмента', 'Какой сценарий важнее всего проверить в первой версии?'),
    'ai': ('задаче с ИИ', 'Есть ли обезличенный пример входных данных и желаемого результата?')
}
DETAILS = [
    ('design',r'креатив','дизайну для ваших проектов','Какая задача будет первой и в каком формате вы работаете с дизайнером?'),
    ('ads',r'афиш','афишам','Где будут размещаться афиши и какие форматы нужны?'),
    ('tools',r'личн\w* кабинет','личному кабинету','Какие данные должен видеть клиент после входа и где они сейчас хранятся?'),
    ('automation',r'парсер','сбору данных','Есть ли разрешение на выгрузку и пример файла, который нужен на выходе?'),
    ('marketing',r'авито','продвижению на Авито','Какие услуги продвигаете и в каких городах важнее получить заявки?'),
    ('marketing',r'маркетплейс|wildberries','рекламе на маркетплейсах','Какие товары в приоритете и есть ли статистика прошлых кампаний?'),
    ('marketing',r'групп в соц|smm','соцсетям','Для каких площадок нужен контент и кто готовит исходные материалы?'),
    ('marketing',r'b2b','привлечению B2B-клиентов','Какие компании подходят и что для вас считается квалифицированной заявкой?'),
    ('design',r'векториз|отрисов','отрисовке в векторе','Есть ли исходник в хорошем разрешении и в каком формате нужен результат?'),
    ('marketing',r'метрик|аналитик','веб-аналитике','На чём работает сайт и какие действия нужно считать целями?'),
    ('tools',r'веб[- ]сервис|mvp','первой версии сервиса','Какой сценарий нужен для запуска и что можно оставить на второй этап?'),
    ('web',r'гостиниц|отел[ьяе]|резорт','лендингу для отеля','Как сейчас принимаете бронирования и куда должна вести кнопка на странице?'),
    ('web',r'адвокат|юридическ','сайту для юридических услуг','Какие обращения для вас приоритетны и нужна ли отдельная форма для каждого направления?'),
    ('presentation',r'обучен','учебной презентации','Для каких сотрудников она нужна и есть ли единый шаблон слайдов?'),
    ('packaging',r'флакон|печат|развертк','макетам для печати','Есть ли актуальная развёртка и требования производства к исходникам?'),
    ('web',r'аудит|пользовательск\w+ опыт','аудиту сайта','Где чаще теряются пользователи и какие действия на сайте важнее всего проверить?'),
    ('marketing',r'яндекс[. ]бизнес','Яндекс Бизнесу','Карточка организации уже подтверждена и в каких городах вы работаете?'),
    ('web',r'калькулятор','дизайну калькулятора','Есть ли готовые расчёты и список полей для мобильной версии?'),
    ('web',r'бронирова|записью','сайту с записью','Уже используете сервис бронирования или нужно подобрать его под задачу?'),
    ('integration',r'остатк','синхронизации остатков','Какая система хранит актуальные остатки и как часто нужно их обновлять?'),
    ('integration',r'форм\w*.{0,60}(?:битрикс|crm|amo)', 'формам на сайте', 'Создаём в CRM новую сделку при каждой заявке или обновляем существующую?'),
    ('integration',r'\bapi\b','связке через API','Какие данные нужно передавать и как обрабатывать повторы?'),
    ('automation',r'сверк|прайс|остатк','сверке данных','В каких форматах приходят файлы и по какому полю можно сопоставить позиции?'),
    ('automation',r'бот', 'боту', 'Какое действие пользователь должен завершить в боте первым?'),
    ('automation',r'кп\b|коммерческ\w+ предлож','автоматизации КП','Откуда брать данные для предложения и кто согласует итоговый файл?'),
    ('automation',r'битрикс|bitrix','задаче с Битрикс','Какая версия уже установлена и что важно сохранить при настройке?'),
    ('web',r'лендинг|одностранич', 'лендингу', 'Какая главная цель страницы — заявка, покупка или переход в каталог?'),
    ('web',r'интернет[- ]магазин','интернет-магазину','Где сейчас хранится каталог и как обновляются остатки?'),
    ('web',r'тильд|tilda','сайту на Tilda','Страницы уже собраны или нужно начать со структуры?'),
    ('ai',r'голосов','голосовому помощнику','Какой один сценарий стоит проверить в пилоте и когда нужен оператор?'),
    ('ai',r'подбор','подбору товаров','Где хранится каталог и по каким критериям подбирать комплект?'),
    ('marketing',r'директ|рся','рекламе в Директе','Уже настроена аналитика заявок или это тоже входит в задачу?'),
    ('marketing',r'seo|сео|трафик','поисковому трафику','По каким разделам сайта важнее всего проверить динамику заявок?'),
    ('tools',r'калькулятор','калькулятору','Есть ли пример расчёта с известным результатом для проверки формул?'),
]
EXTRA = {
    'integration': r'\b(?:интеграц\w*|интегратор\w*|синхрониз\w*|api|вебхук\w*|webhook|связать|подключить\s+(?:оплат|форм))\b',
    'automation': r'сверк\w* (?:цен|прайс|остатк)|сопостав\w* (?:прайс|товар|номенклатур)|обмен данными|выгрузк\w* (?:остатк|данных)|автоматизир|(?:telegram|телеграм|чат)[- ]?бот|bitrix|мойсклад',
    'tools':r'калькулятор|сметн\w* расчет|личн\w* кабинет|дашборд|веб[- ]сервис',
    'ai':r'\b(?:ии|ai|claude)\b|gpt|нейросет',
    'design':r'векторизац|отрисова\w* в вектор', 'web':r'промосайт', 'ads':r'\bкреативы\b', 'marketing':r'яндекс[. ]бизнес|яндекс[. ]метрик|веб[- ]аналитик|лидогенерац|директ(?:а|у|е)?\b|сео\b|привести клиент|трафик|(?:ведени\w*|настро\w*|специалист по) реклам|ведени\w+ групп в соц|(?:нужна|заказать) реклам[ау]\b'
}
ORDER = ('integration','automation','ai','marketing','logo','branding','presentation','social','packaging','ads','web','tools','design')
BLOCKS = [
    (r'заказчик выбрал исполнителя|исполнитель (?:уже )?выбран|нашли исполнителя|проект (?:завершен|закрыт)|вакансия в архиве','Исполнитель найден или набор закончен'),
    (r'продается готовый|продать сайт|автор\w* учебн\w* работ|поиск\w* заказов|вирусн\w* видео|сделать видео|съемк\w* ролик|занятость постоянная|(?:которым|кому) (?:мы )?можем помочь', 'Продажа, услуги исполнителя или непрофильная работа'),
    (r'(?:прием|сбор) (?:предложений|заявок|откликов) (?:уже )?(?:заверш|закончен|закрыт)|тендер (?:уже )?заверш|(?:аккаунт|профиль) (?:заказчика|автора) (?:за)?блокир|заказчик (?:за)?блокирован', 'Приём завершён или автор заблокирован'),
    (r'ищ\w* .{0,55}на интервью|участи\w* в (?:исследовании|опросе)|дизайнер\w* (?:квартир|интерьер)|18\+|написани\w* отзыв|заказн\w* отзыв', 'Исследование, тематика или непрофильная услуга'),
    (r'бот\w* .{0,120}(?:очеред|заня\w* (?:свободн\w* )?мест)|автоматич\w* (?:бронировани|заняти)\w* (?:очеред|мест)', 'Бронирование с неподтверждёнными правами'),
    (r'заказ закрыт|тендер заверш|уже нашли|неактуаль|не актуаль|исполнитель найден|набор закрыт|вакансия закрыт|отклики закрыты', 'Заказ закрыт'),
    (r'(?<!\w)(?:kwork|fl\.ru|freelance\.ru|workzilla|weblancer|upwork|fiverr|profi\.ru|авито\.ру|avito\.ru|hh\.ru|workspace\.ru|youdo|freelancehunt|freelance\.habr|work-zilla|конкурс|на бирже|отклик\w* на (?:бирже|площадке|сайте))', 'Биржа или внешний конкурс'),
    (r'внесите|страхово\w* взнос|залог|платн\w* доступ|предоплат\w* от исполнител|оплат\w* (?:за )?(?:доступ|контакт|регистраци|материалы|активаци)|выкуп\w* товар|коды? из смс|млм|заказн\w* отзыв|покупк\w* отзыв|пассивный доход|без вложений|казино|igaming|ставки на спорт|массов\w* рассылк|рассылк\w* смс|написать отзывы|размещени\w* отзыв', 'Риск или исключённая тематика'),
    (r'#(?:помогу|резюме|услуги)|(?:ищу|возьму) (?:нов\w* )?(?:заказ|клиент|проект|работу)|(?:предлагаю|оказываю) (?:свои )?услуги|я (?:веб-)?дизайнер\b|мое портфолио', 'Предложение исполнителя'),
    (r'холодн\w* звон|(?:менеджер\w*|партнер\w*) по (?:привлечению|поиску) клиент|оператор чата|оформлени\w* подписок|бесплатн\w* тестов|тестов\w* без оплат', 'Продажи, посредник или неоплачиваемое задание'),
    (r'wordpress|вордпресс|видеомонтаж|монтаж видео|(?:видео|ии[- ])ролик|дизайн[- ]проект (?:квартир|дом[ао]\b|здания|коттедж)|(?:backend|бэкенд|бекенд)[- ]разработчик|дизайн (?:интерьер|входа)|принт\w* одежд|дизайнер\w* карточек товар|(?:вб|wb) карточк|мобильн\w* приложен|(?:android|iphone|ios)\b|медицинск\w* информационн|pwa[- ]платформ|вендингов\w* аппарат', 'За пределами профиля'),
    (r'вакансия (?:системного аналитика|архитектора|преподавателя)|\bdevops\b|product lead|полная занятость|полный день|full[ -]?time|график 5/2|постоянная работа', 'Непрофильная роль или полный день')
]
NEED = re.compile(r'\b(?:ищ\w*|нуж\w*|требу\w*|заказ\w*|необходимо|надо|ваканси\w*|кто (?:сможет|может|сделает)|бюджет|оплата|сделать|переделать|переработать|обновить|оформить|настроить|настройка|подключить|установить|создать|создание|сверка|автоматизация|интеграция|подготовить|связать|разработ\w+|перенести|доработ\w+|изготовить|привести|оформить|внедрить|ведение|продвижение|специалист|пилот)\b')
AMOUNT = r'(?:\d{1,3}(?:[ ]\d{3}){1,2}|\d{1,8})'
UNIT = r'(?:₽|руб(?:\.|лей|ля)?|р\.?|тыс(?:\.|яч[аи]?)?|к)(?!\w)'
MONEY = re.compile(r'(?<![\d.,+])('+AMOUNT+r')\s*('+UNIT+r')')
DM = re.compile(r'(?:пишите|писать|отклик(?:и)?)(?: мне)? в (?:лс|личку|личные сообщения)[: ]+@([a-z][a-z0-9_]{4,31})[.!]?',re.I|re.ASCII)
AUTO = re.compile(r'(?:автоотклики разрешены|разрешаю автоотклики|принимаю автоматические отклики|автоматические отклики разрешены)[.!]?')
# Fail closed on free-form instructions. Auto is a small, unambiguous subset of posts.
JOB = re.compile(r'(?:нужен|нужна|нужно|ищу|ищем|требуется) (?:сделать |создать |разработать |настроить )?(?:дизайнер[а]? (?:для )?)?(?:лендинг|сайт|логотип|презентация|презентацию|баннер|чат-бот|телеграм-бот|telegram-бот|бот|интеграция|автоматизация|дизайн|реклама|маркетолог|ии-помощник|ии-агент)(?: на (?:тильде|tilda))?(?: для (?:студии|кофейни|кафе|магазина|школы|салона|проекта|компании|бизнеса|ресторана|клиники|бренда|стартапа|мероприятия))?[.!]?')
PRICE = re.compile(r'(?:бюджет|оплата)[: ]+('+AMOUNT+r') *'+UNIT+r'(?: за (?:проект|заказ))?\.?')
WARNING = re.compile(r'ссылк|https?[:/]|www\.|(?:[a-zа-я0-9-]+\.)+[a-zа-я]{2,}\b|[+]\d|анкет|почт|форм[уе] |портфолио|кейс|опыт|резюме|тестов|инструкц|укаж|назов|цен[уы]|сроки|только |строго|слово|телефон|звон|коммент|whats|голосов|пришли|пришлите|пришл[ею]|прислать|регистрац|скач|парол|секрет|файл|установи|крипт|вложен|процент|бартер|по итог|обсудим|договорн|от \d|до \d|предоплат|аванс|ставк|рассрочк|штраф|в час|за час|в месяц|%|[$€]|часов|бриф|смет|в отклике|заявк\w* через|\bне |нельзя|без |запрещ|запрет|заверш|никаких|игнорир|не пиш|вместо|прочти|исключ|результат|услови|оплат\w* (?:после|при)|депозит|бесплатн|вопрос\w* (?:только|не)')
OFFICE = re.compile(r'в офисе|офис в |только офис|очн\w* встреч|на месте|выезд|релокац|гибрид')
REMOTE = re.compile(r'удален|дистанцион|из дома|remote')
URGENT = re.compile(r'срочно|сегодня|к утру|завтра|горит|за \d+ час|один день|дедлайн')
def norm(s):
    return base.normalize(unicodedata.normalize('NFKC',s or ''))

def defaults(f):
    return dict(services=[k for k in ORDER if k in f.services or (k=='integration' and 'automation' in f.services)],
                include=[],exclude=f.stop_words[:],locations=[],remote=True,unknown=f.allow_unknown_budget,
                minimum=f.min_budget,mode='search',hour=2,day=5,threshold=92,sources=[],rev=0)

def draft(topic,t):
    task,ask=COPY[topic]
    for category,rx,context,question in DETAILS:
        if category==topic and re.search(rx,t):
            task,ask=context,question
            break
    return 'Здравствуйте! Пишу по '+task+'. '+ask

def fingerprint(text):
    # Remove handles before punctuation, otherwise spaces swallow the @ first.
    stripped=re.sub(r'@\w+|https?://\S+|\b(?:автоотклики разрешены|разрешаю автоотклики|принимаю автоматические отклики|автоматические отклики разрешены|удаленно|срочно)\b',' ',norm(text))
    stripped=re.sub(r'(?<=\d) +(?=\d)','',stripped)
    stripped=re.sub(r'[\W_]+',' ',stripped).strip()
    return hashlib.sha256(stripped.encode()).hexdigest()

def assess(inc,p,now,max_age=60):
    raw=inc.text or ''
    t=norm(raw)
    lines=[x.strip() for x in re.split(r'\n|(?<=[.!])\s+',t) if x.strip()]
    v=Verdict()
    v.contact,_=base.extract_contact(inc)
    v.contact.access_hash=0
    v.expired=not 0<=now-inc.posted_at<=min(60,max_age)*60
    hits={k for k,rx in base.SERVICE_RX.items() if rx.search(t)}
    hits.update(k for k,rx in EXTRA.items() if re.search(rx,t))
    if re.search(r'макет\w*.{0,55}(?:флакон|упаков|этикетк)|дизайн упаковки',t):
        hits.add('packaging')
        hits.discard('logo')
    if 'branding' in hits and re.search(r'рестайлинг|правил\w* (?:его )?применен',t):
        hits.discard('logo')
    if 'design' in hits and 'ads' in hits and 'креативн' in t and not re.search(r'баннер|афиш|буклет|макет',t):
        hits.discard('ads')
    if 'marketing' in hits and re.search(r'реклам|директ|воронк',t) and not re.search(r'связать|настроить интеграци|через api',t):
        hits.difference_update({'ai','integration','automation'})
    if 'ai' in hits and ('агент' in t or 'помощник' in t):
        hits.discard('integration')
    if 'web' in hits and 'marketing' in hits and re.search(r'^(?:нужен )?лендинг',t):
        hits.discard('marketing')
    if 'web' in hits and 'tools' in hits and 'дизайн' in t:
        hits.discard('tools')
    if 'web' in hits and 'design' in hits and len(hits)>1:
        hits.discard('design')
    if 'marketing' in hits and re.search(r'^(?:seo|продвижение|аудит трафика)',t):
        hits.discard('automation')
    topics=[k for k in ORDER if k in hits and k in p['services']]
    v.services=topics[:]
    remote=bool(REMOTE.search(t))
    office=bool(OFFICE.search(t))
    urgent=bool(URGENT.search(t))
    location=next((x for x in p['locations'] if norm(x) in t),'')
    geo=location or next((x for x in ('Москва','Санкт-Петербург','Ижевск','Казань','Россия','СНГ','МСК') if norm(x) in t),'')
    other_currency=bool(re.search(r'[$€₸]|usd|eur|usdt|доллар|крипт|биткоин',t))
    amounts=list(MONEY.finditer(t))
    unit_rate=bool(re.search(r'(?:в |за |/)(?:час|день|сутки|месяц|слайд|шт|недел|отзыв)|/ч\b',t))
    vague=bool(re.search(r'\b(?:от|до) *\d|\d\s*[-–—]\s*\d|договорн|обсудим',t))
    rubles=base.parse_budget(t) if amounts and not other_currency and not unit_rate else None
    v.budget=rubles
    quality='ставка' if unit_rate else 'валюта' if other_currency else 'проверить сумму' if vague or len(amounts)>1 else 'сумма' if rubles else 'нет суммы'
    role='офис/гибрид' if office else 'удалённо' if remote else 'не указан'
    e=dict(topic=topics[0] if topics else '',format=role,region=geo,urgent=urgent,payment=quality,
           score=0,sendable=False,auto=False,reason='',draft='',target='')
    def stop(reason):
        v.reason=e['reason']=reason
        return v,e
    for rx,reason in BLOCKS:
        if re.search(rx,t):
            return stop(reason)
    if re.search(r'\bотзыв(?:ы|ов)\b',t) and not re.search(r'блок|раздел|виджет|отображ|добавить|верстк|вывод|анализ|модерац|перенос',t):
        return stop('Неясна задача с отзывами')
    if re.search(r'\b(?:холодн\w* (?:аутрич|рассылк)|поиск клиентов|публикация отзывов|видеоредактор|монтаж рилс|монтаж клипов|дизайн квартир|системное администрирование)\b',t):
        return stop('Продажи или неподходящий формат')
    if base.SPAM_RX.search(t) or re.search(r'платн\w* (?:подписк|контакт)|доступ к контакт|продам|заработ\w* на|#(?:услуги|реклама)\b',t):
        return stop('Реклама или рискованное предложение')
    if base.MARKETPLACE_CARD_RX.search(t) and 'парсер' not in t:
        return stop('Карточки маркетплейсов')
    if any(norm(w) in t for w in p['exclude'] if w.strip()):
        return stop('Стоп-слово')
    if p['include'] and not any(norm(w) in t for w in p['include']):
        return stop('Нет обязательного слова')
    if office and p['remote']:
        return stop('Требуется присутствие')
    if p['locations'] and not location and not remote:
        return stop('География не совпала')
    if not topics or (set(topics)=={'design'} and base.OFFTOPIC_RX.search(t)):
        return stop('Нет подходящей услуги')
    headline=bool(len(t)<=150 and not base.PROVIDER_RX.search(t) and
        re.search(r'^(?:[\s#\W]*)(?:(?:мобильный |новый |недорогой |продающий |корпоративный |сметный )?(?:лендинг|сайт|логотип|дизайн|фирменный стиль|брендбук|презентаци[яи]|векторизация|баннер|чат[- ]бот|калькулятор|аудит|интеграция|seo|smm|контекстная реклама|автоматизация)|поддержка|доработка)\b',t))
    if len(t.strip())<10 or not (NEED.search(t) or headline or rubles or re.search(r'разов|долгосроч|срок|в команду',t)):
        return stop('Нет явной задачи')
    if rubles and rubles<p['minimum']:
        return stop('Ниже минимального бюджета')
    if not rubles and not p['unknown']:
        return stop('Нет сопоставимого бюджета в рублях')
    v.relevant=True
    contacts=[DM.fullmatch(s) for s in lines if DM.fullmatch(s)]
    author=(inc.author_username or '').lower()
    direct=bool(len(contacts)==1 and t.count('@')==1 and inc.author_user_id and
                author==contacts[0][1] and not author.endswith('bot') and
                v.contact.user_id==inc.author_user_id and v.contact.username.lower()==author)
    if direct:
        e['target']=author
    priced=bool(rubles and len(amounts)==1 and not (vague or unit_rate or other_currency)
                and any(PRICE.fullmatch(s) for s in lines))
    danger=bool(inc.links or WARNING.search(t) or len(t)>1000 or len(topics)>2 or
                base.PROVIDER_RX.search(t) or re.search(r'[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]',raw))
    permissions=[s for s in lines if AUTO.fullmatch(s)]
    simple=bool(lines and JOB.fullmatch(lines[0]) and len(lines)==3+len(permissions)+int(remote)
                and len(permissions)<=1 and (not remote or any(s in ('удаленно','удаленно.') for s in lines)))
    score=35+15*bool(NEED.search(t))+15*priced+15*direct+10*simple+5*remote+5*bool(permissions)-15*danger-10*v.expired
    e['score']=score=max(1,min(100,score))
    v.confidence='high' if score>=90 else 'medium' if score>=60 else 'low'
    e['draft']=draft(topics[0],t)
    reasons=[]
    if not direct: reasons.append('Нет единственного явного ЛС автору')
    if not priced: reasons.append('Уточнить оплату')
    if danger or not simple or office: reasons.append('Проверить условия и способ ответа')
    if v.expired: reasons.append('Срок для отправки истёк')
    if getattr(inc,'restricted_reply',False): reasons.append('Пересылка, вложение или служебный аккаунт')
    e['sendable']=not reasons
    if not permissions: reasons.append('Нет разрешения на автоотклик')
    if score<p['threshold']: reasons.append('Ниже порога')
    e['auto']=not reasons
    e['quality']='нужны детали' if danger or not simple else 'краткое ТЗ'
    e['reason']=' · '.join(reasons) or 'Явное согласие автора, пройдены фильтры'
    return v,e
