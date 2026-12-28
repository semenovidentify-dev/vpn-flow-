"""Private offer cards. Draft figures are never part of generated client copy."""
from __future__ import annotations

import json
import re
from aiohttp import web
from sf.models import SERVICE_LABELS
from qualify import ORDER, COPY
from outbox import atomic, ensure
from works import text, link, formats

TITLES={
    'presentation':'Презентации и КП','web':'Сайты и Tilda','integration':'Формы и интеграции',
    'tools':'Калькуляторы и интерфейсы','automation':'Автоматизация','ai':'Нейросети',
    **{k:SERVICE_LABELS[k] for k in ('logo','branding','design','ads','packaging','social','marketing')}
}
# Internal V55 hypotheses, for a specific scope only. No implicit customer offer.
EXAMPLES={
    'presentation':('Могу начать с обложки, основного предложения и одного примера. Так согласуем подачу до вёрстки остальных слайдов.',9000,'2–3 рабочих дня','Первые три слайда по готовому тексту'),
    'integration':('Проверю одну форму с телефона, сверю поля и метки у получателя и покажу результат на тестовой заявке.',12000,'2–4 рабочих дня','Одна форма Tilda и один получатель'),
    'tools':('Соберу в Figma путь от ввода параметров до результата, включая ошибки и мобильный экран.',18000,'3–5 рабочих дней','Макет калькулятора с готовой формулой'),
    'automation':('Предлагаю проверить одну формулу на обезличенных примерах и отдельно разобрать расхождения.',12000,'','Проверка одной формулы в таблице'),
    'web':('Могу доработать существующую страницу и проверить путь клиента до заявки на телефоне и компьютере.',0,'','Доработка существующего сайта')
}

def initial():
    services={}
    for key in TITLES:
        offer,minimum,days,scope=EXAMPLES.get(key,(COPY[key][0].strip(),0,'',TITLES[key]))
        services[key]=dict(active=True,offer=offer,minimum=minimum,days=days,scope=scope,confirmed=False)
    return dict(rev=0,intro='Я Максим Семёнов, занимаюсь визуальной упаковкой бизнеса и материалами для продаж.',
                skills='Презентации, сайты на Tilda, интерфейсы расчётов, привлечение клиентов, нейросети и автоматизация.',
                portfolio='https://semenov.media',contact='@ask_semenov',services=services)

def clean(value):
    ensure(isinstance(value,dict) and set(value)==set(initial()) and type(value['rev']) is int)
    v={k:text(value[k],limit,True) for k,limit in [('intro',190),('skills',280),('contact',120)]}
    v['portfolio']=link(value['portfolio'])
    services=value['services']
    ensure(isinstance(services,dict) and set(services)==set(ORDER))
    v['services']={}
    for k,data in services.items():
        ensure(isinstance(data,dict) and set(data)=={'offer','minimum','days','scope','active','confirmed'})
        ensure(type(data['minimum']) is int and 0<=data['minimum']<=50_000_000,'Проверьте минимальный бюджет.')
        ensure(type(data['active']) is bool and type(data['confirmed']) is bool)
        item=dict(offer=text(data['offer'],280,True),scope=text(data['scope'],90),
                  days=text(data['days'],55),minimum=data['minimum'],
                  active=data['active'],confirmed=data['confirmed'])
        ensure(item['scope'] and item['offer'],'Заполните задачу и текст предложения.')
        v['services'][k]=item
    return v

def allowed_text(body,media):
    message=text(body,1024,True)
    ensure(message and len(message.encode('utf-16-le'))<=2048,'Текст пуст или слишком длинный.')
    ensure(not re.search(r'(?:javascript|file|data|tg|ftp|http):',message,re.I),'Укажите публичную ссылку HTTPS.')
    if 'link' not in media:
        ensure(not re.search(r'://|www\.|\b[\w-]+\.[a-zа-я]{2,}\b',message,re.I),'Заказчик не принимает ссылки.')
    for url in re.findall(r'(?i)https://\S+',message):
        link(url)
    return message

class Offers:
    def __init__(self,outbox):
        self.q=outbox

    def key(self):
        return 'commercial10:'+str(self.q.core.works.uid)

    def get(self):
        raw=self.q.store.get_kv(self.key())
        return json.loads(raw) if raw else initial()

    def api(self,d):
        if d['action']=='business':
            ensure(set(d)=={'action'})
            return dict(business=self.get(),labels=TITLES)
        if d['action']=='business-save':
            ensure(set(d)=={'action','business'})
            b=d['business']
            v=clean(b)
            with atomic(self.q.db):
                old=self.get()
                if b['rev']!=old['rev']:
                    raise web.HTTPConflict()
                v['rev']=old['rev']+1
                self.q.store.set_kv(self.key(),json.dumps(v,ensure_ascii=False))
                # Revalidate pending approvals in the same transaction. An in-flight
                # media upload must pass Outbox.current() again before the final RPC.
                for row in self.q.db.execute("""SELECT lead,detail FROM sf_reviews
                          WHERE state IN ('draft','queued')""").fetchall():
                    e=json.loads(row['detail'])
                    if e.get('owner',self.q.core.works.uid)!=self.q.core.works.uid:
                        continue
                    key=e.get('offerTopic') or e.get('topic')
                    item=v['services'].get(key)
                    if not item or not item['active']:
                        self.q.set(row['lead'],'manual','Услуга отключена. Проверьте прежний черновик.')
                    elif item['confirmed'] and item['minimum'] and (
                            not e.get('budget') or e['budget']<item['minimum']):
                        self.q.set(row['lead'],'manual','Проверьте бюджет с учётом нового минимума.')
                self.q.event('business','Коммерческий профиль обновлён')
            return dict(business=v,labels=TITLES)
        ensure(set(d)=={'action','id','pickRev','text','caseLinks'} and type(d['id']) is int
               and 0<d['id']<2**53 and type(d['pickRev']) is int and type(d['caseLinks']) is bool)
        lid=d['id']
        with atomic(self.q.db):
            row=self.q.db.execute("""SELECT r.*,l.text FROM sf_reviews r JOIN leads l
                             ON l.id=r.lead WHERE r.lead=?""",(lid,)).fetchone()
            ensure(row and row['state'] in ('draft','manual'),'Черновик уже обработан.')
            ensure(row['revision']==self.q.profile()['rev'],'Изменились правила поиска.')
            e=json.loads(row['detail'])
            ensure(e.get('draft') and e.get('owner',self.q.core.works.uid)==self.q.core.works.uid)
            if d['pickRev']!=e.get('pickRev',0):
                raise web.HTTPConflict()
            media=formats(row['text'])
            e.update(draft=allowed_text(d['text'],media),allowedMedia=media,edited=True,
                     caseLinks=d['caseLinks'] and 'link' in media,pickRev=d['pickRev']+1)
            self.q.core.works.payload(e,False)
            self.q.db.execute('UPDATE sf_reviews SET detail=? WHERE lead=?',(json.dumps(e),lid))
            self.q.event('rewrite','Изменён текст отклика',lid)
        return self.q.info(dict(action='info',id=lid))

