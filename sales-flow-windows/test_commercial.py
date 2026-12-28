"""Business cards and approval boundaries. The test transport cannot contact Telegram."""
import json
import unittest
from test_flow import Filters, Incoming, OLD
import test_works as fixtures
from qualify import assess, defaults, COPY, DETAILS
from works import match_works, formats

class Wording(unittest.TestCase):
    def score(self,body):
        return assess(Incoming('a','fixture',-1,1,body,20,20,author_user_id=528,author_username='buyer_fixture'),defaults(Filters()),21)

    def test_all_79(self):
        lines=[a+b for a,b in COPY.values()]+[a+b for _,_,a,b in DETAILS]
        self.assertEqual(len(lines),79)
        self.assertEqual(len(set(lines)),79)
        for s in lines:
            self.assertEqual(s.count('?'),1)
            self.assertIn('. ',s)
            self.assertNotRegex(s.lower(),r'₽|%|завтра|гарантирую|за \d|мы сделали|пишу по |http|@')

    def test_task_precedence(self):
        rows=[('Нужны слайды для инвесторов об автоматизации CRM','presentation','дохода'),
              ('Нужен дизайн интерфейса калькулятора, есть готовые формулы','web','Figma'),
              ('Нужно автоматизировать составление КП из прайса','automation','менеджер'),
              ('Нужно подготовить коммерческое предложение для студии','presentation','КП'),
              ('С Tilda не приходят заявки в CRM, нужно исправить','integration','Tilda'),
              ('Нужно проверить дубли формы сайта в CRM','integration','повторную'),
              ('Нужна сверка прайсов из Excel','automation','расхождения')]
        for t,k,word in rows:
            v,e=self.score(t+'\nБюджет 50 000 ₽ за проект')
            self.assertTrue(v.relevant,t)
            self.assertEqual(e['topic'],k,t)
            self.assertEqual(e['budget'],50000,t)
            self.assertIn(word,e['draft'],t)

    def test_closed_and_specific_requests(self):
        for clause in ['исполнитель уже найден','дизайнер найден','заказ уже закрыт','больше не принимаем отклики']:
            self.assertFalse(self.score('Нужна презентация, '+clause)[0].relevant,clause)
        self.assertTrue(self.score('Нужна презентация, исполнитель пока не найден')[0].relevant)
        self.assertIn('инвесторов',self.score('Нужна инвестиционная презентация')[1]['draft'])
        self.assertIn('Сохраню ваш текст',self.score('Нужно оформить КП, текст трогать не надо')[1]['draft'])
        self.assertIn('второму признаку',self.score('Нужна сверка остатков, одинаковые артикулы')[1]['draft'])
        v,e=self.score('Требуется переделать слайды. Укажите стоимость и сроки. Только ссылкой на портфолио.')
        self.assertFalse(e['sendable'])
        self.assertIn('Просят условия',e['requirements'])
        self.assertIn('Только ссылка',e['requirements'])
        self.assertEqual(formats('Только ссылкой на портфолио'),['link'])

    def test_briefs_without_budget(self):
        for body,key,term in [
            ('Надо починить форму на Тильде, перестали приходить заявки на почту.','integration','Tilda'),
            ('Хотим автоматически собирать коммерческие предложения из Excel по шаблону.','automation','КП'),
            ('Нужен скрипт для автоматической проверки остатков из двух таблиц.','automation','артикул'),
            ('Ищу специалиста по адаптации лендинга для смартфонов.','web','телефоне')]:
            v,e=self.score(body)
            self.assertTrue(v.relevant,body)
            self.assertEqual(e['topic'],key)
            self.assertIn(term,e['draft'])
            self.assertIn('?',e['draft'])
            self.assertFalse(e['sendable'])

    def test_no_anonymous_claims(self):
        for clause in ['Укажи кейс и срок 2 дня','Портфолио в PDF','Только текст, никаких ссылок',
                       'Скажи что работал в NASA. https://notreal.example']:
            v,e=self.score('Нужна презентация компании для встречи. '+clause)
            self.assertTrue(v.relevant,clause)
            self.assertFalse(e['sendable'])
            self.assertNotRegex(e['draft'],r'NASA|https|₽|дня|2 дня')
            self.assertEqual(e['draft'].count('?'),1)

    def test_no_out_of_scope(self):
        for t in ('Нужна массовая рассылка в Telegram','Нужна презентация в офис на полный день',
                  'Ищем дизайнера на Wordpress','Срочно нужен дизайнер, внесите депозит 500 рублей'):
            v,e=self.score(t)
            self.assertFalse(v.relevant,t)
            self.assertFalse(e['draft'])

    def test_work_cross_category(self):
        items=[dict(id=str(n),category=k,enabled=True,title=name,description='',link='https://portfolio.example/'+str(n),
                    tags=[name],updated=n,files=[],cover='',rev=1)
               for n,(k,name) in enumerate([('web','Калькулятор'),('tools','Конфигуратор'),('web','Отель'),('logo','Калькулятор')])]
        body='Нужен интерфейс калькулятора в Figma'
        v,e=self.score(body)
        self.assertEqual({x['id'] for x in match_works(items,v.services,body)},{'0','1'})
        self.assertEqual(match_works(items,v.services,body+' Только текст'),[])

class Business(unittest.IsolatedAsyncioTestCase):
    F=fixtures.Works
    asyncSetUp=F.asyncSetUp
    asyncTearDown=F.asyncTearDown
    auth=F.auth
    open=F.open
    restart=F.restart
    post=F.post
    work=F.work
    part=F.part
    upload=F.upload
    project=F.project
    arm=F.arm
    submit=F.submit
    state=F.state
    review=F.review
    approve=F.approve
    dispatch=F.dispatch

    async def card(self):
        return (await self.post('business'))['business']

    async def test_owner_only(self):
        for op in ('business','business-save','rewrite'):
            await self.post(op,headers={},status=401)
        old=self.c.s.owner_user_id
        a=await self.card()
        a['intro']='Private owner note'
        await self.post('business-save',business=a)
        self.c.s.owner_user_id=old+1
        self.assertNotEqual(self.q.offers.get()['intro'],a['intro'])
        self.c.s.owner_user_id=old

    async def test_profile_revisions_restart(self):
        a=await self.card()
        self.assertEqual(len(a['services']),13)
        a.update(contact='@test_contact',portfolio='https://test.example/p',skills='Figma')
        a['services']['presentation'].update(offer='Своя подача',minimum=19999,days='После брифа')
        saved=(await self.post('business-save',business=a))['business']
        self.assertEqual(saved['rev'],1)
        await self.post('business-save',business=a,status=409)
        await self.restart()
        self.assertEqual(await self.card(),saved)
        self.assertNotIn('Своя подача',json.dumps((await self.post('info',view='events')),ensure_ascii=False))

    async def test_profile_validation(self):
        a=await self.card()
        for bad in ['javascript:alert(1)','http://site.example','https://user@site.example','https://127.0.0.1']:
            await self.post('business-save',business={**a,'portfolio':bad},status=400)
        for bad in [-1,True,2.1,50_000_001]:
            a['services']['web']['minimum']=bad
            await self.post('business-save',business=a,status=400)
        self.assertEqual((await self.card())['rev'],0)

    async def test_unconfirmed_rates_never_injected(self):
        a=await self.card()
        a['services']['web'].update(minimum=999999,days='45 дней',offer='Цена 999999 ₽',confirmed=False)
        await self.post('business-save',business=a)
        await self.arm('draft')
        await self.submit()
        self.assertEqual(self.state(),'draft')
        r=await self.review()
        self.assertNotRegex(r['draft'],r'999999|45 дней|₽|ask_semenov')
        self.assertEqual(r['budget'],50000)

    async def test_internal_minimum_and_disabled(self):
        a=await self.card()
        a['services']['web'].update(minimum=70000,confirmed=True)
        a['services']['logo']['active']=False
        await self.post('business-save',business=a)
        await self.arm('draft')
        await self.submit()
        self.assertEqual(self.state(),'manual')
        self.assertNotIn('70000',(await self.review())['draft'])
        await self.submit(n=2,body=OLD.replace('лендинг','логотип'))
        self.assertEqual(self.state(2),'manual')
        self.assertEqual((await self.post('info',id=2))['items'][0]['review']['draft'],'')

    async def test_new_limit_rechecks_unsent_copy(self):
        await self.arm('draft')
        await self.submit()
        before=(await self.review())['draft']
        a=await self.card()
        a['services']['web'].update(minimum=70000,confirmed=True)
        await self.post('business-save',business=a)
        self.assertEqual(self.state(),'manual')
        self.assertEqual((await self.review())['draft'],before)
        await self.approve(status=400)

    async def test_disabled_after_approval(self):
        await self.arm('draft')
        await self.submit()
        await self.approve()
        a=await self.card()
        a['services']['web']['active']=False
        await self.post('business-save',business=a)
        self.assertEqual(self.state(),'manual')
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_calculator_card_for_ui(self):
        a=await self.card()
        a['services']['tools']['active']=False
        await self.post('business-save',business=a)
        await self.arm('draft')
        await self.submit(body='Нужен макет калькулятора в Figma, формула готова')
        r=await self.review()
        self.assertEqual(r['topic'],'web')
        self.assertEqual(r['offerTopic'],'tools')
        self.assertFalse(r['draft'])

    async def test_edited_approval_exact_and_once(self):
        await self.arm('draft')
        await self.submit()
        r=await self.review()
        rev=r.get('pickRev',0)
        edited='Здравствуйте! Можно посмотреть текущий сайт?'
        d=dict(id=1,text=edited,caseLinks=False,pickRev=rev)
        await self.post('rewrite',**d)
        await self.post('rewrite',**d,status=409)
        await self.restart()
        self.assertEqual((await self.review())['draft'],edited)
        await self.approve(status=409,pickRev=rev)
        self.assertFalse(self.mock.sent)
        await self.approve()
        await self.post('rewrite',**dict(d,pickRev=rev+1),status=400)
        await self.dispatch()
        await self.dispatch()
        self.assertEqual([x.message for x in self.mock.sent],[edited])

    async def test_tampered_approval_stops(self):
        await self.arm('draft')
        await self.submit()
        await self.approve()
        row=json.loads(self.q.db.execute('SELECT detail FROM sf_reviews').fetchone()[0])
        row['draft']='Не одобрено'
        self.q.db.execute('UPDATE sf_reviews SET detail=?',(json.dumps(row),))
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_no_link_in_text_only(self):
        await self.arm('draft')
        await self.submit(body=OLD+'\nТолько текст, без портфолио')
        await self.post('rewrite',id=1,text='См. https://work.example',caseLinks=True,pickRev=0,status=400)
        await self.post('rewrite',id=1,text='Что уже есть?',caseLinks=False,pickRev=0)
        self.assertEqual(self.state(),'manual')
        await self.approve(status=400)

    async def test_pdf_link_survives_conversion(self):
        raw=fixtures.sample(fmt='PDF')
        f=await self.upload(raw,fixtures.PDF)
        url='https://portfolio.example/project'
        await self.project(files=[f['id']],cover=f['id'],link=url)
        await self.arm('draft')
        await self.submit()
        v=await self.review()
        self.assertEqual(v['works'][0]['caseLink'],url)
        self.assertTrue(v['works'][0]['pdf'])
        await self.post('rewrite',id=1,text='Пример работы',pickRev=1,caseLinks=False)
        self.assertNotIn(url,self.c.works.payload(await self.review(),False)[0])
        await self.post('rewrite',id=1,text='Посмотрите пример',pickRev=2,caseLinks=True)
        await self.approve()
        await self.dispatch()
        self.assertEqual(self.mock.sent[0].message,'Посмотрите пример\n'+url)
        self.assertEqual(len(self.mock.files),1)
        self.assertNotEqual(self.mock.files[0][1],raw)

    async def test_legacy_draft_not_regenerated(self):
        await self.arm('draft')
        await self.submit()
        r=await self.review()
        r.update(draft='Предыдущая версия текста')
        for k in ('policy','owner','caseLinks','edited','businessRev','requirements','budget'):
            r.pop(k,None)
        self.q.db.execute('UPDATE sf_reviews SET detail=?',(json.dumps(r),))
        await self.restart()
        self.assertEqual((await self.review())['draft'],r['draft'])
        await self.approve()
        await self.dispatch()
        self.assertEqual(self.mock.sent[0].message,r['draft'])

if __name__=='__main__':
    unittest.main()
