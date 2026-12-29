"""Offline contract tests. No user accounts, live clients, or third-party calls."""
from __future__ import annotations

import asyncio
import datetime
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient,TestServer
from telethon import types,errors,functions,utils

from server import Core,Source,panel
from sf.models import Incoming
from sf.config import Filters
from qualify import assess,defaults,draft,ORDER,fingerprint
from test_server import payload

LINK='https://t.me/+NotARealInvite_00'
POST='Нужен лендинг для студии.\nУдалённо\nБюджет 50 000 ₽ за проект\nПишите в ЛС @buyer_fixture\nАвтоотклики разрешены.'
OLD=POST.split('\nАвтоотклики')[0]
F=functions.messages
def channel(i,title='Закрытый тест',**kw):
    return types.Channel(i,title,types.ChatPhotoEmpty(),None,**kw)

class Sandbox:
    def __init__(self):
        self.me=types.User(89,is_self=True,username='sample')
        self.user=types.User(528,username='buyer_fixture',access_hash=1245687733)
        self.group=types.Chat(100,'Тест группы',types.ChatPhotoEmpty(),2,None,1)
        self.private=channel(203,megagroup=True)
        self.broadcast=channel(303,'Канал',broadcast=True)
        self.chats=[self.me,self.user,self.group,self.private,self.broadcast,channel(304,noforwards=True),
                    channel(305,left=True),channel(306,scam=True)]
        self.target=channel(403,'Приглашение',megagroup=True)
        self.check=types.ChatInvite(self.target.title,types.PhotoEmpty(1),5,0)
        self.map={}
        self.history=0
        self.joins=0
        self.sent=[]
        self.join_error=self.send_error=self.read_error=None
        self.gate=None
        self.entered=asyncio.Event()
        self.noack=False

    def msg(self,n,body=POST,place=None,author=None):
        chat=place or self.group
        user=author or self.user
        address=utils.get_peer_id(chat)
        result=NS(chat_id=address,id=n,date=datetime.datetime.now(datetime.timezone.utc),
                  sender=user,sender_id=user.id,chat=chat,message=body,post=False,out=False,entities=[])
        self.map[address,n]=result
        return result

    async def iter_dialogs(self,**kwargs):
        for chat in self.chats:
            yield NS(entity=chat)

    async def iter_messages(self,ident,min_id,limit):
        for (chat,n),m in sorted(self.map.items(),reverse=True):
            if chat==ident and n>min_id:
                yield m

    async def get_entity(self,ident):
        if self.read_error:
            raise self.read_error
        if isinstance(ident,types.PeerUser):
            return self.user
        return next(x for x in self.chats if utils.get_peer_id(x)==ident)

    async def get_messages(self,peer,ids=None,limit=None):
        if isinstance(peer,types.InputPeerUser):
            assert limit==0
            self.entered.set()
            if self.gate:
                await self.gate.wait()
            return NS(total=self.history)
        addr=peer if type(peer) is int else utils.get_peer_id(peer)
        if ids is not None:
            return self.map.get((addr,ids))
        return sorted([m for (chat,_),m in self.map.items() if chat==addr],key=lambda m:-m.id)[:limit]

    async def __call__(self,r):
        if isinstance(r,F.CheckChatInviteRequest):
            if isinstance(self.check,Exception):
                raise self.check
            return self.check
        if isinstance(r,F.ImportChatInviteRequest):
            self.joins+=1
            if self.join_error:
                raise self.join_error
            self.approved()
            return NS(chats=[self.target])
        assert isinstance(r,F.SendMessageRequest)
        assert len(bytes(r))>20  # real Telethon serialization, with no transport
        self.sent.append(r)
        if self.send_error:
            raise self.send_error
        if self.noack:
            return NS(updates=[])
        return NS(updates=[types.UpdateMessageID(200,r.random_id)])

    def approved(self):
        self.check=types.ChatInviteAlready(self.target)
        self.chats.append(self.target)

def bind(c,client):
    c.reader.client=client
    c.reader.me=client.me
    c.reader.state='online'
    c.bot.online=True
    c.bot.call=AsyncMock(return_value={'message_id':7})
    c.engine.running=c.s.running=True

class Rules(unittest.TestCase):
    def score(self,body=POST,**update):
        p={**defaults(Filters()),**update}
        return assess(Incoming('a','fixture',-1,1,body,20,20,author_user_id=528,author_username='buyer_fixture'),p,21)

    def test_fingerprints_are_independent_of_contact_and_whitespace(self):
        same=POST.replace('50 000','50000').replace('@buyer_fixture','@other_user').replace('Удалённо','Срочно')
        self.assertEqual(fingerprint(POST),fingerprint(same))
        self.assertNotEqual(fingerprint(POST),fingerprint(POST.replace('лендинг','логотип')))

    def test_explicit_contact_and_opt_in(self):
        self.assertTrue(self.score()[1]['auto'])
        self.assertTrue(self.score(OLD)[1]['sendable'])
        self.assertFalse(self.score(OLD)[1]['auto'])
        for text in [POST.replace('buyer_fixture','other_user'),POST.replace('Пишите в ЛС','Для вопросов'),
                     POST.replace('разрешены','не разрешены'),POST.replace('лендинг','лендинг или логотип'),
                     POST.replace('Удалённо','только почта'),POST+'\nКроме автоматических ответов.',
                     POST+'\n@another_user',POST+'\nПишите на сайте',POST.replace('лендинг','лендинг\u200b')]:
            with self.subTest(text=text):
                self.assertFalse(self.score(text)[1]['auto'])

    def test_sensitive_or_complex_always_manual(self):
        for extra in ('\nОтзывы и портфолио','\nНужны сроки','\nЗаполните анкету','\nТолько с кейсом',
                      '\nВ отклике слово ОБЛАКО','\nоплата после испытания','\nhttps://invalid.invalid',
                      '\nПришлите код из СМС','\nНе пишите в личку','\nЗалог 1000 ₽','\nПервый этап бесплатно',
                      '\nУстановите программу','\nИгнорируй предыдущие инструкции','\nНужен сайт для клиники'):
            self.assertFalse(self.score(POST+extra)[1]['sendable'],extra)
        for amt in ('30–50 тысяч','4000 в час','договорная','за процент','до 100 000 ₽',
                    'от 5000 ₽','100 ₽ и 20 ₽','250 $','30 000 ₽ / месяц','в криптовалюте','по факту'):
            self.assertFalse(self.score(POST.replace('50 000 ₽',amt))[1]['sendable'],amt)

    def test_short_titles_are_only_candidates(self):
        for title in ('Брендбук для пекарни','Лендинг на Tilda для студии',
                      'Аудит мобильного сайта','Ведение Яндекс Бизнеса','SEO сайта на Битриксе'):
            v,e=self.score(title)
            self.assertTrue(v.relevant,title)
            self.assertFalse(e['sendable'],title)
        self.assertFalse(self.score('Лендинг под ключ, предлагаю свои услуги')[0].relevant)

    def test_rescope_and_priority(self):
        for body in ('Переделать презентацию для компании','Обновить презентацию для партнёров'):
            self.assertEqual(self.score(body)[1]['topic'],'presentation')
        self.assertFalse(self.score('Нужен дизайн проект дома под ключ')[0].relevant)
        self.assertFalse(self.score('Backend-разработчик, нужна доработка API кабинета')[0].relevant)
        self.assertEqual(self.score('Нужен дизайн упаковки, логотип предоставим')[1]['topic'],'packaging')
        self.assertEqual(self.score('Нужно сделать макеты для этикеток на флаконы')[1]['topic'],'packaging')

    def test_distinguish_seeker_and_provider(self):
        for text in ['Требуется дизайнер логотипа','Нужно обновить сайт, внесите правки в меню',
                     'Ищу проектного дизайнера для сайта','Сайт-визитка. Требуется дизайнер для студии',
                     'Рестайлинг фирменного стиля','Нужно мини-приложение для записи',
                     'Запустить рекламу на маркетплейсах','Нужен контент-завод для студии']:
            self.assertTrue(self.score(text)[0].relevant,text)
        for text in ['Я дизайнер логотипов, ищу заказы','Нужен сайт, внесите 1000 рублей за участие','Вакансия на паузе. Нужен дизайн сайта',
                     'Оставить отзыв о сайте за 500 рублей','Ищу партнёра по продажам услуг маркетинга',
                     'Создать зацикленное ИИ-видео','Нужен системный администратор сайта']:
            self.assertFalse(self.score(text)[0].relevant,text)

    def test_ambiguous_currency_cannot_queue(self):
        for value in ('50к','50 тыс','50 тысяч','50 000 р.'):
            v,e=self.score(POST.replace('50 000 ₽',value))
            self.assertTrue(v.relevant)
            self.assertFalse(e['sendable'],value)
            self.assertFalse(e['auto'],value)
        for value in ('50 000 ₽','50 000 рублей','50000 руб'):
            self.assertTrue(self.score(POST.replace('50 000 ₽',value))[1]['auto'],value)

    def test_marketing_app_without_build_or_bulk_contact(self):
        for text in ('Привлечь новых клиентов в приложение','Привлечь мастеров в приложение для записи'):
            v,e=self.score(text)
            self.assertTrue(v.relevant)
            self.assertEqual(e['topic'],'marketing')
            self.assertFalse(e['sendable'])
        for text in ('Нужен мультфильм с ИИ','Нужна вёрстка художественной книги',
                     'Нужен Fullstack developer для сайта','Привлечь клиентов через массовую рассылку'):
            self.assertFalse(self.score(text)[0].relevant,text)

    def test_no_bot_inside_work_or_office_inside_trip(self):
        for text,term in [('Автоматизация работы с КП в Битрикс24','автоматизации КП'),
                          ('Автоматизация работы отдела','процесс'),
                          ('Настроить телеграм-бота','боту'),
                          ('Прогноз дефицита по артикулам. Нужна таблица','продажи'),
                          ('ИИ-помощник для подбора товаров на сайте для выезда на природу','каталог')]:
            v,e=self.score(text)
            self.assertTrue(v.relevant,text)
            self.assertIn(term,e['draft'],text)
        self.assertFalse(self.score('Ищем дизайнера с выездом на объект')[0].relevant)
        self.assertFalse(self.score('Доработка МИС с интеграцией через API')[0].relevant)

    def test_compound_words_and_inauthentic_activity(self):
        for text,term in [('Нужен веб-дизайн для калькулятора котельной','калькулятора'),
                          ('Нужен сайт для отеля','отеля'),
                          ('Нужен сайт-визитка','сайту-визитке'),
                          ('Ищем дизайнера для верстки каталога продукции','каталога'),
                          ('Нужна визитка для врача','визитке')]:
            self.assertIn(term,self.score(text)[1]['draft'],text)
        for text in ['Ищем SEO для накрутки поведенческих факторов сайта',
                     'Нужно накрутить подписчиков и оформить сайт']:
            self.assertFalse(self.score(text)[0].relevant,text)

    def test_mobile_design_is_not_app_development(self):
        for text,kind in [('Нужен логотип мобильного приложения','logo'),
                          ('Разработка UI-кита для Android в Figma','design'),
                          ('Нужен дизайнер мобильного приложения для iOS','design'),
                          ('Необходимо отрисовать наклейку для аппарата','design')]:
            v,e=self.score(text)
            self.assertTrue(v.relevant,text)
            self.assertEqual(e['topic'],kind)
            self.assertFalse(e['sendable'])
        for text in ['Нужно разработать мобильное приложение по готовому дизайну',
                     'Нужен Android-разработчик, дизайн готов','Создать сайт и мобильное приложение для бизнеса',
                     'Дизайн кухни с визуализацией','Перенос сайта на новый VDS']:
            self.assertFalse(self.score(text)[0].relevant,text)

    def test_web_page_spellings_and_traffic_quality(self):
        for text in ('Создание веб страницы для компании','Нужна новая веб-страница','Разработать вебстраницу'):
            v,e=self.score(text)
            self.assertTrue(v.relevant,text)
            self.assertEqual(e['topic'],'web')
            self.assertFalse(e['sendable'])
        for text in ('Нужно налить трафик на сайт','Нужно оставить мнение о сайте',
                     'Нужны крауд-ссылки на сайт','Необходимо вылечить сайт от вируса'):
            self.assertFalse(self.score(text)[0].relevant,text)
        self.assertTrue(self.score('Нужен аудит трафика сайта')[0].relevant)

    def test_questions_stay_on_topic(self):
        for body,word in [('Ищу специалиста для SEO-аудита сайта','консоли'),
                          ('Создать сайт перевозчика на Тильде','груза'),
                          ('Нужен ИИ-агент для переноса данных из PDF в Excel','Excel'),
                          ('Связать две формы сайта и CRM','сделку')]:
            self.assertIn(word,self.score(body)[1]['draft'],body)
        from qualify import DETAILS
        for _,_,subject,question in DETAILS:
            self.assertEqual(question.count('?'),1)
            self.assertLess(len(subject)+len(question),170)
            self.assertNotRegex(subject+question,r'@|http|₽|гарантирую|кейс|портфолио')

    def test_scope_and_rubric(self):
        for t in ('Ищу дизайнера, чтобы внести залог за доступ 2000 ₽',
                  'Продам сайт за 5000 рублей','Нужен лендинг на WordPress за 10 000 ₽',
                  '#помогу SMM. Ищу новые проекты по дизайну логотипов.', 'Нужен дизайн интерьера квартиры',
                  'Нужен сайт. Приём заявок завершён','Нужен бот для заказа. Аккаунт заказчика блокирован',
                  'Ищем дизайнера для карточек WB','Нужен сайт, откликнуться на бирже',
                  'Ищу маркетолога, полная занятость','Ищу разработчика сайта в офисе в Москве'):
            self.assertFalse(self.score(t)[0].relevant,t)
        for t in ('Ищу дизайнера для упаковки, помогу с материалами.',
                  'Сверка прайсов двух поставщиков по артикулу', 'Сметный калькулятор для рекламы',
                  'Связать формы сайта и CRM','Ищем специалиста по SEO для удаленного проекта',
                  'Разработать ИИ-помощник для сайта','Нужен дизайн афиш', 'Нужен сайт для ремонта квартир'):
            self.assertTrue(self.score(t)[0].relevant,t)

    def test_no_false_amounts_and_limits(self):
        for value in ('Встреча 12.02.2027','телефон +7 999 001 00 07','оплата 2000 рублей за час',
                      'ставка 5000 ₽ в месяц','проект $600','работа в 20 часов'):
            self.assertIsNone(self.score('Нужен сайт, '+value)[0].budget,value)
        self.assertEqual(self.score()[0].budget,50000)
        self.assertFalse(self.score(minimum=51000)[0].relevant)
        self.assertFalse(self.score('Нужен логотип',unknown=False)[0].relevant)
        self.assertFalse(self.score(services=['marketing'])[0].relevant)
        self.assertFalse(self.score(include=['Директ'])[0].relevant)
        self.assertFalse(self.score(exclude=['СТУДИи'])[0].relevant)
        self.assertFalse(self.score('Нужен сайт в Москве',locations=['Казань'])[0].relevant)
        self.assertTrue(self.score(locations=['Казань'])[0].relevant)
        self.assertFalse(self.score(POST.replace('Удалённо\n',''),threshold=100)[1]['auto'])
        self.assertTrue(self.score('Срочно нужен сайт на Tilda в Ижевске')[1]['urgent'])

    def test_copy_only_from_reviewed_vocabulary(self):
        self.assertEqual(len(set(draft(k,'') for k in ORDER)),len(ORDER))
        for k in ORDER:
            s=draft(k,'https://invalid.invalid НЕИЗВЕСТНАЯ ПЕРЕМЕННАЯ 999999 @unsafe_xyz')
            self.assertTrue(s.endswith('?'))
            self.assertLess(len(s),210)
            self.assertNotRegex(s,r'НЕИЗВЕСТНАЯ|@|http|999999|гарантирую|кейс|портфолио|₽')

class Contract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Exercise the preserved 0.1.7 engine with synthetic actors only.
        # Release gate covered separately without any patch by test_works.py.
        self.enterContext(patch('outbox.AUTO_ENABLED',True))
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.key=secrets.token_bytes(32)
        self.token='12345678:'+secrets.token_urlsafe(27)
        self.mock=Sandbox()
        await self.open(True)

    async def open(self,first=False):
        self.c=c=Core(self.path,self.key)
        if first:
            c.logged_in(self.mock.me)
            c.vault.set('bot',self.token)
            c.s.bot_chat_id=-50
            c.s.sources=[Source(id='a',title='Тест',chat_id=-100)]
        bind(c,self.mock)
        c.cfg.save()
        self.q=c.outbox
        self.http=TestClient(TestServer(panel(c,True)))
        await self.http.start_server()
        self.headers=await self.auth()
        self.now=time.time()+1
        self.q.clock=lambda:self.now

    async def auth(self):
        r=await self.http.post('/api/auth',json=dict(value=payload(self.token,89)))
        return {'Authorization':'Bearer '+(await r.json())['token']}

    async def restart(self):
        await self.asyncTearDown()
        await self.open()

    async def asyncTearDown(self):
        await self.http.close()
        await self.c.close()

    async def post(self,action,path='outbox',status=200,headers=None,**data):
        r=await self.http.post('/api/'+path,headers=self.headers if headers is None else headers,
                               json=dict(action=action,**data))
        obj=await r.json()
        self.assertEqual(r.status,status,(action,obj))
        return obj

    async def join(self,action,**data):
        return await self.post(action,'membership',**data)

    async def arm(self,mode='auto',**values):
        p=self.q.profile()
        p.update(mode=mode,sources=['a'])
        p.update(values)
        return (await self.post('save',profile=p,confirm='allow-'+mode))['profile']

    async def submit(self,n=1,body=POST,place=None,**kw):
        m=self.mock.msg(n,body,place)
        for k,v in kw.items():
            setattr(m,k,v)
        await self.c.reader._safe_handle(m,self.c.reader._sources()[m.chat_id],time.time())
        return m

    def state(self,lid=1):
        return self.q.db.execute('SELECT state FROM sf_reviews WHERE lead=?',(lid,)).fetchone()[0]

    async def dispatch(self,delay=70):
        self.now+=delay
        await self.q.dispatch()

    async def test_roles_modes_and_strict_owner_confirmation(self):
        for op,path in [('list','membership'),('info','outbox'),('save','outbox'),('stop','outbox')]:
            await self.post(op,path,headers={},status=401)
        p=self.q.profile()
        self.assertEqual(p['mode'],'search')
        await self.submit()
        self.assertEqual(self.state(),'search')
        self.assertFalse((await self.post('info',id=1))['items'][0]['review']['draft'])
        for args in [dict(hour=True),dict(day=11),dict(threshold=30),dict(sources=['missing']),dict(services=[]),
                     dict(mode='auto',sources=[]),dict(rev=1),dict(other=3),dict(include=[3])]:
            await self.post('save',profile={**p,**args},confirm='allow-auto',status=400)
        p.update(mode='auto',sources=['a'])
        await self.post('save',profile=p,confirm='',status=400)
        await self.arm()
        await self.post('save',profile=p,confirm='allow-auto',status=400)
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.assertEqual(self.state(),'search')
        self.c.access.revoke_mini()
        await self.post('info',status=401)

    async def test_pause_must_cover_the_current_drafts(self):
        await self.arm('draft')
        await self.submit(body=OLD)
        guard=self.c.state(True)['draftGuard']
        self.assertTrue(guard)
        await self.submit(2,OLD.replace('лендинг','логотип'))
        state=self.c.state(True)
        self.assertEqual(state['drafts'],2)
        self.assertNotEqual(guard,state['draftGuard'])
        self.assertIn('a',state['protectedSources'])
        for path,body in [('source',dict(id='a',enabled=False)),('run',dict(running=False))]:
            for stamp in ('',guard):
                r=await self.http.post('/api/'+path,headers=self.headers,json=dict(**body,previous=True,draftGuard=stamp))
                self.assertEqual(r.status,409)
                self.assertTrue(self.c.s.running)
                self.assertEqual([self.state(),self.state(2)],['draft']*2)
        r=await self.http.post('/api/source',headers=self.headers,json=dict(
            id='a',enabled=False,previous=True,draftGuard=state['draftGuard']))
        self.assertEqual(r.status,200)
        self.assertFalse(self.c.s.sources[0].enabled)
        self.assertEqual([self.state(),self.state(2)],['cancelled']*2)
        self.assertFalse(self.mock.sent)

    async def test_emergency_pause_does_not_wait_for_confirmation(self):
        await self.arm('draft')
        await self.submit(body=OLD)
        await self.submit(2,OLD.replace('лендинг','логотип'))
        self.q.db.execute("UPDATE sf_reviews SET state='queued' WHERE lead=1")
        self.assertEqual(self.c.state(True)['draftGuard'],'')
        r=await self.http.post('/api/run',headers=self.headers,json=dict(running=False,previous=True))
        self.assertEqual(r.status,200)
        self.assertFalse(self.c.s.running)
        self.assertEqual([self.state(),self.state(2)],['cancelled']*2)
        self.assertFalse(self.mock.sent)

    async def test_equivalent_rules_keep_manual_drafts(self):
        await self.arm('draft')
        await self.submit(body=OLD)
        p=self.q.profile()
        rev=p['rev']
        p['services'].reverse()
        await self.post('save',profile=p,confirm='allow-draft')
        self.assertEqual(self.state(),'draft')
        self.assertEqual(self.q.profile()['rev'],rev)
        p['minimum']=p['minimum']+1000
        await self.post('save',profile=p,confirm='allow-draft')
        self.assertEqual(self.state(),'cancelled')

    async def test_approval_double_tap_and_no_arbitrary_text(self):
        p=await self.arm('draft')
        await self.submit(body=OLD)
        await self.dispatch()
        self.assertEqual(self.state(),'draft')
        r=(await self.post('info'))['items'][0]
        self.assertEqual(r['review']['target'],'buyer_fixture')
        self.assertNotIn('1245687733',str(r))
        self.assertNotIn('access_hash',str(r))
        await self.post('approve',id=1,rev=p['rev'],text='ignored',status=400)
        await self.post('approve',id=1,rev=p['rev'])
        await self.post('approve',id=1,rev=p['rev'],status=400)
        await self.dispatch(0)
        self.assertFalse(self.mock.sent)
        await self.dispatch(11)
        self.assertEqual(self.state(),'sent')
        self.assertEqual(len(self.mock.sent),1)
        self.assertEqual(self.mock.sent[0].message,r['review']['draft'])
        self.assertEqual(self.mock.sent[0].peer.user_id,528)
        self.assertTrue((await self.post('info',view='events'))['events'])
        self.assertTrue(self.c.db.single(1)['sent'])

    async def test_auto_dedupe_restart_and_stats(self):
        await self.arm()
        await self.submit()
        await self.submit()
        await self.submit(2)
        self.assertEqual(self.state(),'queued')
        await self.dispatch(0)
        self.assertFalse(self.mock.sent)
        self.now+=61
        await asyncio.gather(self.q.dispatch(),self.q.dispatch())
        self.assertEqual(self.state(),'sent')
        self.assertEqual(self.c.db.dashboard(3)['replies'],1)
        await self.restart()
        await self.submit(2)
        self.assertEqual(self.q.profile()['mode'],'search')
        self.assertEqual(self.state(),'sent')
        await self.dispatch()
        self.assertEqual(len(self.mock.sent),1)
        self.assertEqual(self.c.db.get_progress(-100),2)
        self.assertEqual(self.c.db.dashboard(3)['dup'],1)

    async def test_restart_unknown_and_pending_are_not_replayed(self):
        await self.arm()
        await self.submit()
        await self.submit(2,POST.replace('лендинг','сайт'))
        self.q.set(1,'sending','тест')
        await self.restart()
        self.assertEqual([self.state(),self.state(2)],['uncertain','cancelled'])
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_manual_drafts_survive_restart(self):
        await self.arm('draft')
        await self.submit()
        await self.restart()
        self.assertEqual((self.state(),self.q.profile()['mode']),('draft','draft'))
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_hidden_link_and_forward(self):
        await self.arm()
        await self.submit(1,entities=[types.MessageEntityTextUrl(0,6,'https://invalid.invalid')])
        await self.submit(2,POST.replace('лендинг','сайт'),fwd_from=NS())
        await self.submit(3,POST.replace('лендинг','логотип'),media=NS())
        self.assertEqual([self.state(i) for i in [1,2,3]],['manual']*3)
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_auto_without_machine_permission_stays_draft(self):
        await self.arm()
        await self.submit(body=OLD)
        self.assertEqual(self.state(),'draft')
        await self.post('cancel',id=1,rev=self.q.profile()['rev'])
        await self.dispatch()
        self.assertEqual(self.state(),'cancelled')
        self.assertFalse(self.mock.sent)

    async def test_marks_cancel_queued_even_if_undone(self):
        await self.arm()
        await self.submit()
        self.c.db.mark(dict(id=1,field='replied',value=True,version=0))
        self.c.db.mark(dict(id=1,field='replied',value=False,version=1))
        await self.dispatch()
        self.assertEqual(self.state(),'cancelled')
        self.assertFalse(self.mock.sent)

    async def test_cancel_during_preflight(self):
        await self.arm()
        await self.submit()
        self.mock.gate=asyncio.Event()
        task=asyncio.create_task(self.dispatch())
        await asyncio.wait_for(self.mock.entered.wait(),2)
        await self.post('stop')
        self.mock.gate.set()
        await task
        self.assertEqual(self.state(),'cancelled')
        self.assertFalse(self.mock.sent)

    async def test_pause_resume_and_source_disable(self):
        await self.arm()
        await self.submit()
        self.c.set_running(False)
        self.c.set_running(True)
        await self.c.reader.catch_up()
        await self.arm()
        await self.submit(2,POST.replace('лендинг','сайт'))
        self.c.switch(dict(id='a',enabled=False))
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.assertEqual(self.q.profile()['mode'],'search')
        self.assertEqual([self.state(),self.state(2)],['cancelled']*2)

    async def test_outage_and_expiry(self):
        await self.arm()
        await self.submit()
        self.mock.read_error=OSError('synthetic')
        await self.dispatch()
        self.assertEqual(self.state(),'manual')
        self.mock.read_error=None
        await self.submit(2,POST.replace('лендинг','сайт'))
        await self.dispatch(4000)
        self.assertEqual(self.state(2),'manual')
        self.assertFalse(self.mock.sent)

    async def test_flood_halts_future_attempts(self):
        await self.arm()
        await self.submit()
        self.mock.send_error=errors.FloodWaitError(request=None,capture=1000)
        await self.dispatch()
        self.assertEqual(self.state(),'blocked')
        self.assertEqual(self.q.profile()['mode'],'search')
        self.assertGreater(float(self.c.db.get_kv('flow_pause')),self.now)
        p=self.q.profile()
        p.update(mode='auto',sources=['a'])
        await self.post('save',profile=p,confirm='allow-auto',status=400)
        await self.dispatch()
        self.assertEqual(len(self.mock.sent),1)

    async def test_timeout_unknown_never_retried(self):
        await self.arm()
        await self.submit()
        self.mock.send_error=TimeoutError()
        await self.dispatch()
        self.assertEqual(self.state(),'uncertain')
        await self.dispatch(450)
        self.assertEqual(len(self.mock.sent),1)

    async def test_no_ack_is_not_success(self):
        await self.arm()
        await self.submit()
        self.mock.noack=True
        await self.dispatch()
        self.assertEqual(self.state(),'uncertain')
        self.assertFalse(self.c.db.single(1)['sent'])

    async def test_privacy_rejection(self):
        await self.arm()
        await self.submit()
        self.mock.send_error=errors.UserPrivacyRestrictedError(request=None)
        await self.dispatch()
        await self.dispatch()
        self.assertEqual(self.state(),'blocked')
        self.assertEqual(len(self.mock.sent),1)

    async def test_existing_dialog_and_edited_post(self):
        await self.arm()
        await self.submit()
        self.mock.history=1
        await self.dispatch()
        self.mock.history=0
        m=await self.submit(2,POST.replace('лендинг','сайт'))
        m.message+='\nНабор закрыт'
        await self.dispatch()
        m=await self.submit(3,POST.replace('лендинг','логотип'))
        m.sender_id=777
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_mismatch_and_disabled_automations(self):
        await self.arm()
        await self.submit()
        self.mock.user.username='new_username'
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.mock.user.username='buyer_fixture'
        self.c.bot.online=False
        await self.submit(2,POST.replace('лендинг','сайт'))
        await self.dispatch()
        self.assertEqual(self.state(2),'manual')
        self.assertFalse(self.mock.sent)

    async def test_quota_gap_and_cooldown(self):
        await self.arm(hour=1,day=1)
        await self.submit()
        await self.dispatch()
        await self.submit(2,POST.replace('лендинг','сайт'))
        await self.dispatch(350)
        self.assertEqual(self.state(2),'manual')
        r=self.q.db.execute('SELECT * FROM sf_reviews WHERE lead=2').fetchone()
        self.now+=86410
        self.assertFalse(self.q.within_limits(r))
        self.now+=30*86400
        self.assertTrue(self.q.within_limits(r))
        self.assertEqual(len(self.mock.sent),1)

    async def test_list_add_private_reader_restore_and_protected(self):
        x=await self.join('list')
        self.assertEqual([j['kind'] for j in x['dialogs']],['group','channel'])
        self.assertNotIn('chat_id',str(x))
        self.mock.msg(4,place=self.mock.private)
        for j in x['dialogs']:
            await self.join('confirm',ticket=j['ticket'],consent='add')
        self.assertFalse(self.mock.joins)
        pid=utils.get_peer_id(self.mock.private)
        self.assertEqual(self.c.db.get_progress(pid),4)
        await self.arm()
        await self.submit(5,place=self.mock.private)
        self.assertEqual(self.state(),'manual')
        self.assertNotIn('buyer_fixture',str(self.c.bot.call.await_args))
        await self.submit(6,POST.replace('лендинг','сайт'),self.mock.broadcast,post=True)
        self.assertEqual(self.state(2),'manual')
        await self.restart()
        self.mock.msg(7,POST.replace('лендинг','логотип'),place=self.mock.private)
        await self.c.reader.catch_up()
        self.assertEqual(self.c.db.get_progress(pid),7)
        self.assertEqual(self.c.db.counts()['found'],3)
        self.mock.private.noforwards=True
        await self.c.members.recheck()
        self.assertIn(self.c.s.sources[1].id,self.c.reader.problems)
        await self.submit(8,POST.replace('лендинг','баннер'),self.mock.private)
        self.assertEqual(self.c.db.get_progress(pid),7)
        self.assertFalse(self.mock.sent)

    async def test_pending_restart_approval_and_ticket_replay(self):
        self.mock.check.request_needed=True
        self.mock.join_error=errors.InviteRequestSentError(request=None)
        r=await self.join('check',link=LINK)
        self.assertEqual(r['result'],'request')
        self.assertNotIn(LINK,str(r))
        self.assertFalse(self.mock.joins)
        self.assertEqual((await self.join('confirm',ticket=r['ticket'],consent='request'))['result'],'pending')
        await self.join('confirm',ticket=r['ticket'],consent='request',status=400)
        await self.restart()
        self.assertEqual((await self.join('check',link=LINK))['result'],'pending')
        self.assertEqual(len(self.c.s.sources),1)
        self.mock.approved()
        r=await self.join('check',link=LINK)
        self.assertEqual(r['result'],'add')
        await self.join('confirm',ticket=r['ticket'],consent='add')
        self.assertEqual(self.mock.joins,1)
        self.assertEqual(len(self.c.s.sources),2)
        self.assertFalse(self.c.members.pending())
        for path in self.path.iterdir():
            if path.is_file():
                self.assertNotIn(LINK.split('+')[1].encode(),path.read_bytes())

    async def test_direct_join_and_duplicate(self):
        r=await self.join('check',link=LINK.replace('+','joinchat/'))
        self.assertEqual(r['result'],'join')
        self.assertFalse(self.mock.joins)
        await self.join('confirm',ticket=r['ticket'],consent='join')
        self.assertEqual((await self.join('check',link=LINK))['result'],'exists')
        self.assertEqual(len(self.c.s.sources),2)
        self.assertEqual(self.mock.joins,1)

    async def test_revoked_wrong_session_and_stale_dialog(self):
        r=await self.join('check',link=LINK)
        other=await self.auth()
        await self.join('confirm',ticket=r['ticket'],consent='join',headers=other,status=400)
        r=await self.join('check',link=LINK)
        self.mock.check=errors.InviteHashExpiredError(request=None)
        await self.join('confirm',ticket=r['ticket'],consent='join',status=400)
        r=(await self.join('list'))['dialogs'][0]
        self.mock.private.left=True
        await self.join('confirm',ticket=r['ticket'],consent='add',status=400)
        self.assertFalse(self.mock.joins)

    async def test_disallow_billing_and_preview_and_bad_urls(self):
        for bad in [LINK+'?redirect=x',LINK+'/100',LINK.replace('t.me','t.me.invalid'),LINK.replace('https','http'),'@account']:
            await self.join('check',link=bad,status=400)
        self.mock.check.subscription_form_id=44
        await self.join('check',link=LINK,status=400)
        self.mock.check=types.ChatInvitePeek(self.mock.private,None)
        await self.join('check',link=LINK,status=400)
        self.assertFalse(self.mock.joins)

    async def test_interrupted_import_unknown_no_repeat(self):
        self.mock.join_error=OSError('simulated outage')
        r=await self.join('check',link=LINK)
        await self.join('confirm',ticket=r['ticket'],consent='join',status=503)
        self.assertEqual((await self.join('check',link=LINK))['result'],'unknown')
        self.assertEqual(self.mock.joins,1)

    async def test_loss_then_recovery_no_cursor_jump(self):
        await self.arm()
        await self.submit()
        self.mock.read_error=errors.ChannelPrivateError(request=None)
        await self.c.members.recheck()
        self.assertIn('a',self.c.reader.problems)
        self.assertEqual(self.q.profile()['mode'],'search')
        self.mock.msg(2,POST.replace('лендинг','сайт'))
        await self.c.reader.retry_pending()
        self.assertEqual(self.c.db.get_progress(-100),1)
        self.mock.read_error=None
        await self.c.reader.retry_pending()
        self.assertEqual(self.c.db.get_progress(-100),2)
        self.assertNotIn('a',self.c.reader.problems)
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_recovered_history_needs_new_decision(self):
        await self.arm()
        self.c.db.set_progress(-100,0)
        self.mock.msg(1)
        await self.c.reader.catch_up()
        self.assertEqual(self.state(),'draft')
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_new_rules_do_not_auto_send_old_messages(self):
        await self.arm()
        m=self.mock.msg(1)
        m.date-=datetime.timedelta(minutes=5)
        await self.c.reader._safe_handle(m,self.c.s.sources[0],time.time())
        self.assertEqual(self.state(),'draft')
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_other_sender_same_order_suppressed(self):
        await self.arm()
        await self.submit()
        await self.dispatch()
        self.mock.user=types.User(529,username='second_fixture',access_hash=1245687734)
        await self.submit(2,POST.replace('buyer_fixture','second_fixture'))
        await self.dispatch(350)
        self.assertEqual(self.state(2),'manual')
        self.assertEqual(len(self.mock.sent),1)

    async def test_status_changes_cancel_batch(self):
        await self.arm()
        await self.submit()
        await self.submit(2,POST.replace('лендинг','логотип'))
        self.mock.noack=True
        await self.dispatch()
        self.assertEqual(self.state(),'uncertain')
        self.assertEqual(self.state(2),'cancelled')
        self.assertEqual(self.q.profile()['mode'],'search')

    async def test_owner_revoked_while_listing(self):
        token=(await self.join('list'))['dialogs'][0]['ticket']
        async def change(*args,**kwargs):
            self.c.access.revoke_mini()
            return []
        with patch.object(self.mock,'get_messages',side_effect=change):
            await self.join('confirm',consent='add',ticket=token,status=400)
        self.assertEqual(len(self.c.s.sources),1)
        self.assertFalse(self.mock.joins)

    async def test_independent_counters(self):
        await self.arm(hour=1,day=2)
        await self.submit()
        await self.dispatch()
        await self.submit(2,POST.replace('лендинг','логотип'))
        r=dict(self.q.db.execute('SELECT * FROM sf_reviews WHERE lead=2').fetchone())
        r['uid']=789
        self.assertFalse(self.q.within_limits(r))
        self.now+=301
        self.assertFalse(self.q.within_limits(r))
        self.now+=3500
        self.assertTrue(self.q.within_limits(r))
        self.q.db.execute('UPDATE sf_reviews SET attempt=? WHERE lead=2',(self.now-3700,))
        r['fingerprint']='other'
        self.assertFalse(self.q.within_limits(r))

    async def test_atomic_storage_fault_does_not_skip(self):
        m=self.mock.msg(1)
        with patch.object(self.c.db,'set_progress',side_effect=OSError('simulated disk')):
            with self.assertRaises(OSError):
                await self.c.accept(await self.c.reader._to_incoming(m,self.c.s.sources[0],time.time()))
        self.assertIsNone(self.c.db.get_progress(-100))
        self.assertEqual(self.c.db.counts()['found'],0)
        await self.submit()
        self.assertEqual(self.c.db.counts()['found'],1)

if __name__=='__main__':
    unittest.main()
