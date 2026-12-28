"""0.1.8: real HTTP, SQLite, image/PDF decoders and MTProto serialization, no Telegram transport."""
import asyncio
import io
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from PIL import Image
from telethon import functions, types
import test_flow
from test_flow import Sandbox, OLD
from works import PART, MAX_FILE, match_works
from upgrade import snapshot

F=functions.messages
PNG='image/png'
PDF='application/pdf'

def sample(color='navy',fmt='PNG',big=False):
    im=Image.new('RGB',(800,410) if big else (120,90),color)
    buf=io.BytesIO()
    kw={'compress_level':0} if big else {}
    if fmt=='PDF':
        kw.update(save_all=True,append_images=[Image.new('RGB',(110,160),'orange')])
    im.save(buf,fmt,**kw)
    return buf.getvalue()

def entry(**kw):
    return dict(dict(op=secrets.token_hex(16),id='',rev=0,title='Лендинг',description='Для студии',tags=['Tilda','Лендинг'],
                     category='web',link='',enabled=True,cover='',files=[]),**kw)

class Media(Sandbox):
    def __init__(self):
        super().__init__()
        self.files=[]
        self.hook=None

    async def upload_file(self,raw,file_name):
        self.files.append((file_name,raw))
        if self.hook:
            self.hook()
        return types.InputFile(len(self.files),1,file_name,'synthetic')

    async def __call__(self,r):
        if isinstance(r,F.UploadMediaRequest):
            assert len(bytes(r))>20
            if isinstance(r.media,types.InputMediaUploadedPhoto):
                return NS(photo=types.Photo(len(self.files),2,b'X',None,[],1))
            return NS(document=types.Document(len(self.files),2,b'X',None,'application/pdf',150,1,[]))
        if isinstance(r,(F.SendMediaRequest,F.SendMultiMediaRequest)):
            assert len(bytes(r))>20
            self.sent.append(r)
            if self.send_error:
                raise self.send_error
            data=r.multi_media if hasattr(r,'multi_media') else [r]
            return NS(updates=[types.UpdateMessageID(200+i,x.random_id) for i,x in enumerate(data) if not i or not self.noack])
        return await super().__call__(r)

class Works(unittest.IsolatedAsyncioTestCase):
    # Reuse the synthetic server fixture, explicitly without the 0.1.7 auto-mode override.
    open=test_flow.Contract.open
    auth=test_flow.Contract.auth
    asyncTearDown=test_flow.Contract.asyncTearDown
    restart=test_flow.Contract.restart
    post=test_flow.Contract.post
    arm=test_flow.Contract.arm
    async def submit(self,*args,**kw):
        # Rendering on a Windows runner can take longer than the old fixture's
        # one-second offset. Advance the test clock before creating each post.
        self.now=max(self.now,time.time()+1)
        return await test_flow.Contract.submit(self,*args,**kw)

    state=test_flow.Contract.state
    dispatch=test_flow.Contract.dispatch

    async def asyncSetUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.key=secrets.token_bytes(32)
        self.token='12345678:'+secrets.token_urlsafe(27)
        self.mock=Media()
        await self.open(True)

    async def work(self,action,**kw):
        return await self.post(action,'works',**kw)

    async def part(self,key,raw,at=0,status=200,headers=None):
        resp=await self.http.post('/api/works/part',params=dict(id=key,at=str(at)),data=raw,
                             headers=self.headers if headers is None else headers)
        self.assertEqual(resp.status,status,await resp.text())
        return await resp.json()

    async def upload(self,raw,mime=PNG,status=200):
        key=(await self.work('begin',size=len(raw),mime=mime))['id']
        for pos in range(0,len(raw),PART):
            await self.part(key,raw[pos:pos+PART],pos)
        return await self.work('finish',id=key,status=status)

    async def project(self,color=None,**kw):
        data=entry(**kw)
        if color:
            f=await self.upload(sample(color))
            data.update(cover=f['id'],files=[f['id']])
        data.update(await self.work('save',**data))
        return data

    async def review(self):
        return (await self.post('info',id=1))['items'][0]['review']

    async def approve(self,**kw):
        p=self.q.profile()
        rev=(await self.review()).get('pickRev',0)
        return await self.post('approve',id=1,rev=p['rev'],**dict({'pickRev':rev},**kw))

    async def test_anonymous_owner_and_scope(self):
        for op in ('begin','image','save','delete','list','finish'):
            await self.work(op,status=401,headers={})
        await self.part('a'*32,b'1',headers={},status=401)
        self.c.db.set_kv('menu_url','https://office.example')
        r=await self.http.post('/api/works',headers={**self.headers,'Origin':'https://other.example'},json={'action':'list'})
        self.assertEqual(r.status,403)
        await self.project(link='https://portfolio.example/a')
        self.c.s.owner_user_id=71
        await self.work('list',status=401)
        self.assertEqual(self.c.works.catalog(),{})

    async def test_limits_and_forbidden_formats(self):
        for n in (False,-1,0,MAX_FILE+1):
            await self.work('begin',size=n,mime=PNG,status=400)
        for t in ('text/html','image/svg+xml','application/zip','image/gif',None):
            await self.work('begin',size=100,mime=t,status=400)
        for data,mime in [(b'<svg onload="">',PNG),(b'%PDF-1.6\njunk\n%%EOF',PDF),(sample(),PDF),(sample()[:12],PNG)]:
            await self.upload(data,mime,400)

    async def test_replay_parts_restart_and_preview(self):
        raw=sample(big=True)
        self.assertGreater(len(raw),PART)
        key=(await self.work('begin',size=len(raw),mime=PNG))['id']
        await self.part(key,raw[PART:],PART,400)
        for i in range(2):
            await self.part(key,raw[:PART])
        await self.part(key,b'X'*PART,status=400)
        await self.restart()
        await self.part(key,raw[PART:],PART)
        f=await self.work('finish',id=key)
        self.assertEqual(f,await self.work('finish',id=key))
        w=await self.project(files=[key],cover=key)
        await self.restart()
        self.assertEqual(self.q.db.execute('SELECT original FROM sf_files').fetchone()[0],raw)
        self.assertEqual((await self.work('list'))['items'][0]['id'],w['id'])
        for page in [0,1]:
            response=await self.http.post('/api/works',headers=self.headers,json=dict(action='image',id=key,page=page))
            self.assertEqual(response.headers['Cache-Control'],'no-store')
            self.assertEqual(response.content_type,'image/jpeg')
            self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
            with Image.open(io.BytesIO(await response.read())) as im:
                self.assertEqual(im.width,480 if not page else 800)
        self.assertEqual((await self.http.get('/'+key)).status,404)

    async def test_batch_cover_and_pdf_pages(self):
        pdf=await self.upload(sample(fmt='PDF'),PDF)
        self.assertEqual(pdf['pages'],2)
        keys=[(await self.upload(sample()))['id'],pdf['id']]
        w=await self.project(files=keys,cover=keys[-1])
        for page in [0,1,2]:
            r=await self.http.post('/api/works',headers=self.headers,json=dict(action='image',id=keys[-1],page=page))
            self.assertTrue((await r.read()).startswith(b'\xff\xd8'))
        await self.work('image',id=keys[-1],page=3,status=400)
        w.update(op=secrets.token_hex(16),files=keys[:1],cover=keys[0])
        await self.work('save',**w)
        self.assertFalse(self.q.db.execute('SELECT * FROM sf_file_pages').fetchall())
        await self.work('image',id=keys[1],page=1,status=400)

    async def test_idempotent_save_conflicts_and_delete(self):
        d=entry(link='https://portfolio.example/test')
        one=await self.work('save',**d)
        self.assertEqual(one,await self.work('save',**d))
        await self.work('save',**{**d,'title':'other'},status=400)
        await self.work('save',**entry(link=d['link']),status=400)
        w={**d,**one,'op':secrets.token_hex(16),'title':'Апдейт'}
        await self.work('save',**w)
        await self.work('save',**{**w,'op':secrets.token_hex(16)},status=409)
        await self.work('delete',op=secrets.token_hex(16),**one,status=409)
        action=dict(id=w['id'],op=secrets.token_hex(16),rev=2)
        await self.work('delete',**action)
        await self.work('delete',**action)
        self.assertEqual((await self.work('list'))['items'],[])

    async def test_reject_unsafe_links_and_empty(self):
        for address in ('','javascript:void(0)','http://portfolio.example','https://127.0.0.1/a','https://me:password@site.example',
                        'https://other.example\nX','https://a.example/%0a'):
            await self.work('save',**entry(link=address),status=400)
        await self.work('save',**entry(title=' ',link='https://case.example'),status=400)
        await self.work('save',**entry(link='https://case.example',category='bad'),status=400)
        await self.work('save',**entry(files=['../../file'],cover='../../file'),status=400)

    async def test_file_duplicates_and_ownership(self):
        w=await self.project('navy')
        await self.upload(sample(),status=400)
        await self.work('save',**entry(files=w['files'],cover=w['cover']),status=400)
        await self.work('save',**entry(files=w['files']*2,cover=w['cover']),status=400)
        self.assertEqual(len((await self.work('list'))['items']),1)
        await self.work('delete',id=w['id'],op=secrets.token_hex(16),rev=1)
        await self.work('image',id=w['cover'],page=0,status=400)
        self.assertEqual(self.c.works.quota(),0)

    async def test_cleanup_orphans(self):
        f=await self.upload(sample())
        key=(await self.work('begin',size=3,mime=PNG))['id']
        await self.part(key,b'123')
        self.q.db.execute("UPDATE sf_files SET updated=0")
        self.q.db.execute("UPDATE sf_uploads SET updated=0")
        self.c.works.expire()
        self.assertIsNone(self.c.works.file_meta(f['id']))
        self.assertIsNone(self.c.works.upload(key))
        self.assertEqual(self.q.db.execute('SELECT COUNT(*) FROM sf_parts').fetchone()[0],0)

    async def test_lost_owner_session_during_decode(self):
        key=(await self.work('begin',size=3,mime=PNG))['id']
        await self.part(key,b'123')
        def change(*args):
            self.c.access.revoke_mini()
            return (b'1',b'2')
        with patch('works.render',change):
            await self.work('finish',id=key,status=401)
        self.assertEqual(self.c.works.quota(),0)

    async def test_rank_only_matching_service_and_specifics(self):
        await self.project(link='https://mock.example/1',category='ai')
        await self.project(link='https://mock.example/2',enabled=False)
        await self.project(link='https://mock.example/3',title='Магазин',tags=['корзина'],description='')
        items=list(self.c.works.catalog().values())
        self.assertEqual(match_works(items,['web'],OLD),[])
        for i in range(4,8):
            await self.project(link='https://mock.example/'+str(i),title='Макет',tags=['Tilda'])
        best=await self.project(link='https://mock.example/8')
        picks=match_works(self.c.works.catalog().values(),['web'],OLD+' на Тильде')
        self.assertEqual(len(picks),3)
        self.assertEqual(picks[0]['id'],best['id'])

    async def test_media_requirements(self):
        pdf=await self.upload(sample(fmt='PDF'),PDF)
        png=await self.upload(sample())
        await self.project(link='https://portfolio.example/a',files=[png['id'],pdf['id']],cover=png['id'])
        items=list(self.c.works.catalog().values())
        for clause,choice in [('Портфолио в PDF',pdf['id']),('Только изображения',png['id']),
                              ('Только ссылки','link'),('Без вложений','link'),
                              ('Без ссылок',png['id']),('Только текст',None),
                              ('Примеры не нужны',None),('Без портфолио',None)]:
            found=match_works(items,['web'],OLD+' '+clause)
            self.assertEqual(found[0]['file'] if found else None,choice,clause)

    async def test_no_media_override(self):
        w=await self.project('navy',link='https://portfolio.example/b')
        await self.arm('draft')
        await self.submit(body=OLD+'\nТолько ссылки')
        review=await self.review()
        self.assertEqual(review['works'][0]['file'],'link')
        await self.post('select',id=1,works=[dict(id=w['id'],rev=1,file=w['cover'])],pickRev=1,status=400)

    async def test_jpeg_and_webp_sanitized(self):
        for fmt,mime in [('JPEG','image/jpeg'),('WEBP','image/webp')]:
            meta=await self.upload(sample(fmt=fmt),mime)
            self.assertEqual(meta['mime'],mime)
            safe=self.q.db.execute('SELECT safe FROM sf_files WHERE id=?',(meta['id'],)).fetchone()[0]
            self.assertTrue(safe.startswith(b'\xff\xd8'))

    async def test_disabled_auto_and_search_no_work(self):
        p=self.q.profile()
        p.update(mode='auto',sources=['a'])
        await self.post('save',profile=p,confirm='allow-auto',status=400)
        await self.project(link='https://mock.example/portfolio')
        await self.submit()
        self.assertEqual(self.state(),'search')
        self.assertFalse((await self.review()).get('works'))
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_no_upload_without_explicit_owner(self):
        await self.project('red')
        await self.arm('draft')
        await self.submit()
        self.assertEqual(self.state(),'draft')
        self.assertEqual(len((await self.review())['works']),1)
        await self.dispatch()
        self.assertEqual((self.mock.files,self.mock.sent),([],[]))
        await self.post('approve',id=1,rev=self.q.profile()['rev'],status=409)
        await self.approve(status=409,pickRev=0)
        self.assertFalse(self.mock.files)

    async def test_pick_edit_replace_clear_and_stale_device(self):
        await self.project('red')
        other=await self.project(link='https://mock.example/case',category='logo')
        await self.arm('draft')
        await self.submit()
        choice=dict(id=other['id'],rev=1,file='link')
        await self.post('select',id=1,works=[choice,choice],pickRev=1,status=400)
        await self.post('select',id=1,works=[dict(choice,file='a'*32)],pickRev=1,status=400)
        await self.post('select',id=1,works=[choice],pickRev=1)
        self.assertEqual((await self.review())['works'][0]['link'],other['link'])
        await self.post('select',id=1,works=[],pickRev=1,status=409)
        await self.post('select',id=1,works=[],pickRev=2)
        await self.approve()
        await self.dispatch()
        self.assertIsInstance(self.mock.sent[0],F.SendMessageRequest)
        self.assertNotIn('https',self.mock.sent[0].message)

    async def test_links_only(self):
        await self.project(link='https://mock.example/a')
        await self.project(link='https://mock.example/b')
        await self.arm('draft')
        await self.submit()
        await self.approve()
        await self.dispatch()
        self.assertEqual(len(self.mock.sent),1)
        self.assertEqual(self.mock.sent[0].message.count('https://'),2)
        self.assertTrue(self.mock.sent[0].no_webpage)

    async def test_photo_album_and_case_link_no_repeat(self):
        for v in ('red','navy'):
            await self.project(v)
        await self.project(link='https://mock.example/a')
        await self.arm('draft')
        await self.submit()
        await self.restart()
        self.assertEqual(len((await self.review())['works']),3)
        await self.approve()
        await self.dispatch()
        await self.dispatch()
        self.assertEqual(self.state(),'sent')
        self.assertEqual(len(self.mock.sent),1)
        album=self.mock.sent[0].multi_media
        self.assertEqual(len(album),2)
        self.assertIsInstance(album[0].media,types.InputMediaPhoto)
        self.assertIn('https://mock.example/a',album[0].message)
        self.assertFalse(album[1].message)
        self.assertTrue(all(b.startswith(b'\xff\xd8') for _,b in self.mock.files))
        await self.submit()
        await self.restart()
        await self.dispatch()
        self.assertEqual(len(self.mock.sent),1)

    async def test_single_pdf(self):
        raw=sample(fmt='PDF')
        f=await self.upload(raw,PDF)
        await self.project(files=[f['id']],cover=f['id'])
        await self.arm('draft')
        await self.submit()
        await self.approve()
        await self.dispatch()
        self.assertEqual(self.state(),'sent')
        self.assertIsInstance(self.mock.sent[0],F.SendMediaRequest)
        self.assertEqual(self.mock.sent[0].media.mime_type,PDF)
        self.assertNotEqual(self.mock.files[0][1],raw)

    async def test_mixed_album_partial_ack(self):
        await self.project('red')
        f=await self.upload(sample(fmt='PDF'),PDF)
        await self.project(files=[f['id']],cover=f['id'])
        await self.arm('draft')
        await self.submit()
        await self.approve()
        self.mock.noack=True
        await self.dispatch()
        self.assertEqual(self.state(),'uncertain')
        self.assertTrue(all(isinstance(x.media,types.InputMediaDocument) for x in self.mock.sent[0].multi_media))
        await self.restart()
        await self.dispatch()
        self.assertEqual(len(self.mock.sent),1)
        self.assertEqual(self.q.profile()['mode'],'search')

    async def test_upload_interrupted(self):
        await self.project('black')
        await self.arm('draft')
        await self.submit()
        await self.approve()
        def fail():
            raise TimeoutError()
        self.mock.hook=fail
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.assertEqual(self.state(),'manual')

    async def test_recheck_contact_after_upload(self):
        await self.project('black')
        await self.arm('draft')
        await self.submit()
        await self.approve()
        self.mock.hook=lambda:setattr(self.mock,'history',1)
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.assertEqual(self.state(),'manual')

    async def test_project_change_revokes_approval(self):
        w=await self.project('green')
        await self.arm('draft')
        await self.submit()
        await self.approve()
        w.update(op=secrets.token_hex(16),title='Дополнение')
        await self.work('save',**w)
        self.assertEqual(self.state(),'draft')
        self.assertEqual((await self.review())['works'],[])
        await self.dispatch()
        self.assertFalse(self.mock.sent)

    async def test_delete_while_preparing_stops_send(self):
        w=await self.project('indigo')
        await self.arm('draft')
        await self.submit()
        await self.approve()
        self.mock.hook=lambda:self.c.works.edit(dict(action='delete',id=w['id'],rev=1,op=secrets.token_hex(16)))
        await self.dispatch()
        self.assertFalse(self.mock.sent)
        self.assertEqual(self.state(),'draft')

    async def test_batch_same_digest_no_double_charge(self):
        raw=sample('green')
        a,b=await asyncio.gather(self.upload(raw),self.upload(raw))
        self.assertEqual(a,b)
        self.assertEqual(self.q.db.execute('SELECT count(*) FROM sf_files').fetchone()[0],1)
        self.assertEqual(self.q.db.execute('SELECT count(*) FROM sf_parts').fetchone()[0],0)

    async def test_parallel_replay_same_ticket(self):
        raw=sample('blue')
        key=(await self.work('begin',size=len(raw),mime=PNG))['id']
        await self.part(key,raw)
        results=await asyncio.gather(*(self.work('finish',id=key) for _ in range(3)))
        self.assertTrue(all(f['id']==key for f in results))
        self.assertIsNone(self.c.works.upload(key))

    async def test_parallel_independent_uploads(self):
        files=await asyncio.gather(*(self.upload(sample(c)) for c in ('red','blue','green')))
        ids=[f['id'] for f in files]
        self.assertEqual(len(set(ids)),3)
        w=await self.project(files=ids,cover=ids[-1])
        await self.restart()
        item=self.c.works.catalog()[w['id']]
        self.assertEqual(item['cover'],ids[-1])
        self.assertEqual([x['id'] for x in item['files']],ids)

    async def test_backup_integrity(self):
        w=await self.project('green')
        root=self.path
        for name in ('Control','Backups','State'):
            (root/name).mkdir()
        import sqlite3
        with sqlite3.connect(root/'State'/'server.db') as target:
            self.q.db.backup(target)
        target.close()
        (root/'State'/'settings.json').write_text('{"owner_user_id":89}',encoding='utf-8')
        path=snapshot(root)
        with sqlite3.connect(path/'State'/'server.db') as db:
            self.assertEqual(db.execute('SELECT id FROM sf_works').fetchone()[0],w['id'])
            self.assertEqual(db.execute('SELECT original FROM sf_files').fetchone()[0],sample('green'))
        db.close()

if __name__=='__main__':
    unittest.main()

