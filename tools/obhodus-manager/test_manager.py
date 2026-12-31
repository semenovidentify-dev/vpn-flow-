import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import manager as m

IDENT={'pid':'123','invocation':'a'*32}
CHECK={**IDENT,'cursor':'test-cursor'}
def event(message,pid='123',invocation='a'*32):
    return {'MESSAGE':message,'_PID':pid,'_SYSTEMD_INVOCATION_ID':invocation}
def ack(count,added,removed,closed):
    return event(f'key ring reloaded: {count} '+('key' if count==1 else 'keys')+f' (added {added}, removed {removed}), closed {closed} '+('peer' if closed==1 else 'peers'))

class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        state=Path(self.tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(m,'STATE',state).start()
        patch.object(m,'RING',state/'keys.txt').start()
        # A deployment runs these tests on a real VPS, where both carriers
        # and a valid room may already exist. Never read or poll that state.
        patch.object(m,'KTALK_ROOM',state/'isolated-no-ktalk.room').start()
        patch.object(m,'STATS_URL','http://127.0.0.1:1/stats').start()
        patch.object(m,'KTALK_STATS','http://127.0.0.1:1/stats').start()
        patch.object(m,'CONFIG',state/'unused-mts.yaml').start()
        patch.object(m,'BIN',state/'unused-olcrtc').start()
        patch.object(m,'read_stats',return_value=None).start()
        patch.object(m,'cmd',return_value=type('FixtureCommand',(),{'returncode':1,'stdout':'','stderr':''})()).start()
        patch.object(m,'ready',return_value=True).start()
        patch.object(m,'identity',return_value=IDENT).start()
        patch.object(m,'checkpoint',return_value=CHECK).start()
        self.owner={'id':'1'*32,'name':'Owner','key':'a'*64,'owner':True,'active':True}
        self.guest={'id':'2'*32,'name':'Guest','key':'b'*64,'owner':False,'active':True}
        m.save({'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'','users':[self.owner,self.guest]})
        m.atomic(state/'apply.json',json.dumps({'status':'confirmed','digest':m.ring_digest(),'identity':IDENT,'result':{'count':2,'closed':0}}))
    def test_provider_specific_links_do_not_reuse_display_suffix(self):
        doc=m.load()
        doc['suffix']='$LTE-MTS-Permanent'
        m.save(doc)
        guest=doc['users'][1]; key=guest['key']
        room='https://fixture.ktalk.ru/test-room'
        self.assertEqual(m.mts_link(doc,guest),'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#'+key+'$LTE-MTS-Permanent')
        self.assertEqual(m.ktalk_link(doc,guest,room),'olcrtc://ktalk?datachannel@'+room+'#'+key+'$LTE-KTalk-Permanent')
        self.assertEqual(m.load()['suffix'],'$LTE-MTS-Permanent')
        self.assertIsNone(m.mts_link(doc,dict(guest,active=False)))
        self.assertIsNone(m.ktalk_link(doc,dict(guest,active=False),room))
    def expected_bundle(self,key):
        return 'olcrtc-bundle://v1?mts=https%3A%2F%2Fmy.mts-link.ru%2Fj%2F123%2F456&ktalk=https%3A%2F%2Ffixture.ktalk.ru%2Ftest-room&key='+key+'&name=LTE-Permanent'
    def test_bundle_is_strict_and_no_partial_creation(self):
        doc=m.load()
        room='https://fixture.ktalk.ru/test-room'
        self.assertEqual(m.bundle_link(doc,self.guest,room),self.expected_bundle(self.guest['key']))
        self.assertIsNone(m.bundle_link(doc,dict(self.guest,active=False),room))
        self.assertIsNone(m.bundle_link(doc,self.guest,'https://evil.invalid/test-room'))
        for prefix in ('olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456?x=1#',
                       'olcrtc://mtslink?vp8channel<fps=30>@https://my.mts-link.ru/j/123/456#',
                       'olcrtc://mtslink?vp8channel@https://my.mts-link.ru.evil.invalid/j/123/456#'):
            self.assertIsNone(m.bundle_link(dict(doc,prefix=prefix),self.guest,room))
        old=m.RING.read_bytes()
        with patch.object(m,'KTALK_ROOM',m.STATE/'missing'):
            with self.assertRaises(ValueError): m.create_for_carrier('bundle','c'*32,'Fixture')
        self.assertEqual(m.RING.read_bytes(),old)
    def test_bundle_copy_and_create_require_admin_csrf(self):
        import base64,http.client,threading
        from urllib.parse import urlencode
        room=m.STATE/'ktalk.room'; room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler); srv.password='fixture'; srv.csrf='csrf'
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        def request(action,uid,name='',auth=True,csrf='csrf'):
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            try:
                headers={'Host':'127.0.0.1:8790','Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'}
                if auth: headers['Authorization']='Basic '+base64.b64encode(b'admin:fixture').decode()
                c.request('POST','/',urlencode({'action':action,'csrf':csrf,'id':uid,'name':name}),headers)
                r=c.getresponse(); return r.status,r.read().decode(),r.getheader('Cache-Control')
            finally: c.close()
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()),patch.object(m,'journal_entries',return_value=[ack(3,1,0,0)]),patch.object(m,'active',return_value=True):
            for user in (self.guest,self.owner):
                u=user['id']
                self.assertEqual(request('copy_bundle',u,auth=False)[0],401)
                self.assertEqual(request('copy_bundle',u,csrf='bad')[0],403)
                status,body,cache=request('copy_bundle',u)
                self.assertEqual(status,200); self.assertEqual(cache,'no-store')
                self.assertEqual(json.loads(body)['uri'],self.expected_bundle(user['key']))
            self.assertEqual(request('copy_bundle','f'*32)[0],400)
            status,body,cache=request('create_bundle','c'*32,'Fixture')
            user=m.load()['users'][2]
            self.assertEqual(status,200); self.assertEqual(cache,'no-store')
            self.assertEqual(json.loads(body)['uri'],self.expected_bundle(user['key']))
            self.assertEqual(request('create_bundle','c'*32,'Fixture')[1],body)
            self.assertEqual(len(m.load()['users']),3)
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()),patch.object(m,'journal_entries',return_value=[ack(2,0,1,1)]),patch.object(m,'active',return_value=True):
            m.mutate('block',self.guest['id'],'')
            self.assertEqual(request('copy_bundle',self.guest['id'])[0],400)
            self.assertEqual(json.loads(request('copy_bundle',self.owner['id'])[1])['uri'],self.expected_bundle(self.owner['key']))
    def test_ack_exact(self):
        self.assertEqual(m.read_ack([ack(1,0,1,1)],CHECK,1,(0,1))['closed'],1)
    def test_wrong_pid(self):
        self.assertIsNone(m.read_ack([event('key ring reloaded: 1 key (added 0, removed 1), closed 1 peer',pid='999')],CHECK,1,(0,1)))
    def test_wrong_invocation(self):
        self.assertIsNone(m.read_ack([event('key ring reloaded: 1 key (added 0, removed 1), closed 1 peer',invocation='b'*32)],CHECK,1,(0,1)))
    def test_wrong_count(self):
        with self.assertRaises(ValueError): m.read_ack([ack(2,0,1,0)],CHECK,1,(0,1))
    def test_wrong_delta(self):
        with self.assertRaises(ValueError): m.read_ack([ack(1,0,0,0)],CHECK,1,(0,1))
    def test_kernel_failure(self):
        with self.assertRaises(ValueError): m.read_ack([event('key ring reload failed, stopping')],CHECK,1,(0,1))
    def test_owner_protected(self):
        with self.assertRaises(ValueError): m.mutate('block',self.owner['id'],'')
        self.assertEqual(m.load()['users'][0],self.owner)
    def test_block_timeout_does_not_restore_key(self):
        with patch.object(m,'reload_confirm',side_effect=ValueError('timeout')):
            with self.assertRaises(ValueError): m.mutate('block',self.guest['id'],'')
        self.assertFalse(m.load()['users'][1]['active'])
        self.assertFalse(m.confirmed())
        self.assertNotIn(self.guest['key'],m.RING.read_text().splitlines()[2:])
        with self.assertRaises(ValueError): m.mutate('enable',self.guest['id'],'')
    def test_acknowledged_block(self):
        with patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()), patch.object(m,'journal_entries',return_value=[ack(1,0,1,1)]), patch.object(m,'active',return_value=True):
            m.mutate('block',self.guest['id'],'')
        self.assertTrue(m.confirmed())
        self.assertEqual(m.apply_record()['result']['closed'],1)
        self.assertEqual(m.load()['users'][0],self.owner)
    def test_resync(self):
        old=m.RING.read_bytes()
        m.record_pending()
        with patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()) as command, patch.object(m,'journal_entries',return_value=[ack(2,0,0,0)]), patch.object(m,'active',return_value=True):
            m.mutate('sync','','')
        self.assertTrue(m.confirmed())
        self.assertEqual(m.RING.read_bytes(),old)
        self.assertEqual([c.args for c in command.call_args_list],[('systemctl','kill','--kill-whom=main','--signal=HUP',m.SERVICE)])
    def test_external_change_invalidates_confirmation(self):
        doc=m.load()
        doc['users'][1]['active']=False
        m.save(doc)
        self.assertFalse(m.confirmed())
    def test_process_change_invalidates_confirmation(self):
        with patch.object(m,'identity',return_value={'pid':'124','invocation':'c'*32}):
            self.assertFalse(m.confirmed())
    def test_ui_pending_disables_guest_actions(self):
        m.record_pending()
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}):
            page=m.page('csrf')
        self.assertIn('изменения приостановлены',page)
        self.assertNotIn('value="block"',page)
    def test_ui_copy_and_confirmed_state(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}):
            page=m.page('csrf',nonce='test')
        self.assertIn('Создать ключ',page)
        self.assertIn('Настройте обе комнаты',page)
        self.assertNotIn('class="quick-copy"',page)
        self.assertIn('МТС подтверждены · Толк не настроен',page)
        self.assertIn('nonce="test"',page)


    def reserve_stats(self,sessions=None,ids=None,link='up'):
        d={'link':link,'keys':{},'total':{'up':0,'down':0}}
        if sessions is not None: d['sessions']=sessions
        if ids is not None: d['ring_key_ids']=ids
        return d
    def test_reserve_room_and_dual_links_keep_original_key_ring(self):
        path=m.STATE/'ktalk.room'
        room='https://fixture.ktalk.ru/test-room'
        path.write_text(room+'\n')
        path.chmod(0o600)
        old=m.RING.read_bytes()
        with patch.object(m,'KTALK_ROOM',path), patch.object(m,'active',return_value=True), patch.object(m,'read_stats_raw',return_value=self.reserve_stats()):
            self.assertEqual(m.read_reserve_room(),room)
            with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':False}), patch.object(m,'read_stats',return_value=self.reserve_stats()):
                page=m.page('csrf')
            self.assertIn('Копировать ключ',page)
            self.assertIn('Создать ключ',page)
            self.assertNotIn('Копировать ссылку МТС',page)
            self.assertNotIn('Копировать ссылку Толк',page)
            self.assertNotIn(room,page)
            self.assertNotIn(self.guest['key'],page)
            self.assertEqual(m.bundle_link(m.load(),self.guest,room),self.expected_bundle(self.guest['key']))
            self.assertEqual(page.count('class="quick-copy"'),2)
            self.assertNotIn(self.owner['key'],page)
            self.assertIn('МТС подтверждены · Толк не проверен',page)
        self.assertEqual(m.RING.read_bytes(),old)
    def test_reserve_room_rejects_bad_links_permissions_symlink(self):
        path=m.STATE/'room'
        with patch.object(m,'KTALK_ROOM',path):
            for bad in ('https://evil.invalid/x','https://fixture.ktalk.ru/test-room?x=1','https://fixture.ktalk.ru/test-room/','x'*520):
                path.write_text(bad)
                path.chmod(0o600)
                self.assertIsNone(m.read_reserve_room())
            path.write_text('https://fixture.ktalk.ru/test-room')
            path.chmod(0o666)
            self.assertIsNone(m.read_reserve_room())
            path.unlink()
            target=m.STATE/'target'
            target.write_text('https://fixture.ktalk.ru/test-room')
            path.symlink_to(target)
            self.assertIsNone(m.read_reserve_room())
    def test_transport_status_exact_unknown_and_dual(self):
        kid=m.key_id(self.owner['key'])
        off=self.reserve_stats({})
        for mts,ktalk,want in (
            (self.reserve_stats({kid:1}),off,'Онлайн · МТС'),
            (off,self.reserve_stats({kid:1}),'Онлайн · Толк'),
            (self.reserve_stats({kid:1}),self.reserve_stats({kid:2}),'Онлайн · МТС + Толк'),
            (off,off,'Офлайн'),
            (off,self.reserve_stats(),'Нет данных · Толк'),
            (self.reserve_stats({kid:1}),self.reserve_stats(),'Онлайн · МТС · Толк: нет данных')):
            data=m.live_values(mts,{},True,{'configured':True,'running':True,'stats':ktalk,'sync':None})
            self.assertEqual(data['transports'].get(kid,data['transport_default']),want)
        self.assertEqual(m.live_values(off,{},True,{'configured':True,'running':False,'stats':None,'sync':None})['transport_default'],'Офлайн')
    def test_reserve_sync_only_with_exact_actual_ring(self):
        path=m.STATE/'ktalk.room'
        path.write_text('https://fixture.ktalk.ru/test-room')
        path.chmod(0o600)
        ids=[m.key_id(x['key']) for x in (self.owner,self.guest)]
        with patch.object(m,'KTALK_ROOM',path), patch.object(m,'active',return_value=True):
            for actual,link,expected in ((ids,'up',True),(ids[:1],'up',False),(None,'up',None),(ids,'down',None),(ids*2,'up',None),(['bad'],'up',None)):
                with patch.object(m,'read_stats_raw',return_value=self.reserve_stats(ids=actual,link=link)):
                    self.assertIs(m.reserve_snapshot()['sync'],expected)
    def test_ktalk_copy_not_available_for_blocked_profile(self):
        self.assertIsNone(m.ktalk_link(m.load(),dict(self.guest,active=False),'https://fixture.ktalk.ru/test-room'))
    def test_reserve_http_entry_and_snapshot_never_leak_room_or_raw_keys(self):
        import base64,http.client,threading
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        kid=m.key_id(self.guest['key'])
        ids=[m.key_id(x['key']) for x in (self.owner,self.guest)]
        data=self.reserve_stats({kid:1},ids=ids)
        class Stats(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_GET(self):
                self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(data).encode())
        stats_server=ThreadingHTTPServer(('127.0.0.1',0),Stats)
        thread=threading.Thread(target=stats_server.serve_forever,daemon=True); thread.start()
        self.addCleanup(stats_server.server_close); self.addCleanup(stats_server.shutdown)
        path=m.STATE/'ktalk.room'; room='https://fixture.ktalk.ru/test-room'; path.write_text(room); path.chmod(0o600)
        with patch.object(m,'KTALK_ROOM',path),patch.object(m,'KTALK_STATS','http://127.0.0.1:'+str(stats_server.server_port)+'/stats'),patch.object(m,'active',return_value=True):
            reserve=m.reserve_snapshot()
        self.assertIs(reserve['sync'],True)
        self.addCleanup(setattr,m,'SNAPSHOT',m.SNAPSHOT)
        m.publish_snapshot(self.reserve_stats({}),{},reserve=reserve)
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler); srv.password='fixture'; srv.csrf='csrf'
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        def request(auth):
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            try:
                headers={'Host':'127.0.0.1:8790'}
                if auth: headers['Authorization']='Basic '+base64.b64encode(b'admin:fixture').decode()
                c.request('GET','/?view=snapshot',headers=headers)
                r=c.getresponse(); return r.status,r.read().decode()
            finally: c.close()
        self.assertEqual(request(False)[0],401)
        code,body=request(True); self.assertEqual(code,200)
        live=json.loads(body)['live']
        self.assertEqual(live['transports'][kid],'Онлайн · Толк')
        self.assertEqual(live['values']['ktalk_sync'],'Ключи синхронизированы')
        for secret in (room,self.owner['key'],self.guest['key']): self.assertNotIn(secret,body)

    def test_create_two_provider_links_one_profile_one_key(self):
        path=m.STATE/'ktalk.room'; room='https://fixture.ktalk.ru/test-room'
        path.write_text(room); path.chmod(0o600)
        request_id='c'*32
        with patch.object(m,'KTALK_ROOM',path), patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()), patch.object(m,'journal_entries',return_value=[ack(3,1,0,0)]), patch.object(m,'active',return_value=True):
            mts=m.create_for_carrier('mtslink',request_id,'Fixture guest')
            ktalk=m.create_for_carrier('ktalk',request_id,'Fixture guest')
            self.assertEqual(mts,m.create_for_carrier('mtslink',request_id,'Fixture guest'))
            with self.assertRaises(ValueError): m.create_for_carrier('ktalk',request_id,'Different')
        doc=m.load()
        self.assertEqual(len(doc['users']),3)
        self.assertEqual(doc['users'][:2],[self.owner,self.guest])
        key=doc['users'][2]['key']
        self.assertEqual(mts,'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#'+key+'$LTE-MTS-Permanent')
        self.assertEqual(ktalk,'olcrtc://ktalk?datachannel@'+room+'#'+key+'$LTE-KTalk-Permanent')
        self.assertTrue(m.confirmed())
    def test_create_ktalk_without_room_is_no_mutation(self):
        original=m.RING.read_bytes()
        with patch.object(m,'KTALK_ROOM',m.STATE/'missing'):
            with self.assertRaises(ValueError): m.create_for_carrier('ktalk','c'*32,'Fixture')
        self.assertEqual(original,m.RING.read_bytes())
    def test_http_create_carrier_requires_auth_and_csrf_and_is_idempotent(self):
        import base64,http.client,threading
        from urllib.parse import urlencode
        path=m.STATE/'ktalk.room'; room='https://fixture.ktalk.ru/test-room'
        path.write_text(room); path.chmod(0o600)
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler); srv.password='fixture'; srv.csrf='csrf'
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        def request(action='create_ktalk',auth=True,csrf='csrf'):
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            try:
                headers={'Host':'127.0.0.1:8790','Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'}
                if auth: headers['Authorization']='Basic '+base64.b64encode(b'admin:fixture').decode()
                c.request('POST','/',urlencode({'action':action,'csrf':csrf,'id':'c'*32,'name':'Fixture guest'}),headers)
                r=c.getresponse(); return r.status,r.read().decode(),r.getheader('Cache-Control')
            finally: c.close()
        with patch.object(m,'KTALK_ROOM',path),patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()),patch.object(m,'journal_entries',return_value=[ack(3,1,0,0)]),patch.object(m,'active',return_value=True):
            self.assertEqual(request(auth=False)[0],401)
            self.assertEqual(request(csrf='wrong')[0],403)
            self.assertEqual(len(m.load()['users']),2)
            a=request(); b=request(); c=request('create_mts')
            self.assertEqual((a[0],b[0],c[0]),(200,200,200))
            self.assertEqual(a[1],b[1]); self.assertEqual(a[2],'no-store')
            user=m.load()['users'][2]; self.assertEqual(len(m.load()['users']),3)
            self.assertEqual(json.loads(a[1])['uri'],'olcrtc://ktalk?datachannel@'+room+'#'+user['key']+'$LTE-KTalk-Permanent')
            self.assertEqual(json.loads(c[1])['uri'],'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#'+user['key']+'$LTE-MTS-Permanent')
            self.assertNotIn(self.owner['key'],a[1])
            self.assertNotIn(self.guest['key'],a[1])
    def test_release_selection_excludes_drafts(self):
        rows=[{'tag_name':'v1.0.0','draft':False,'published_at':'2026-01-01T00:00:00Z'},{'tag_name':'v2.0.0','draft':True,'published_at':'2026-02-01T00:00:00Z'},{'tag_name':'v1.1.0-beta.1','draft':False,'prerelease':True,'published_at':'2026-01-15T00:00:00Z'}]
        self.assertEqual(m.choose_release(rows)['tag_name'],'v1.1.0-beta.1')
    def test_release_rejects_unsafe_tag(self):
        with self.assertRaises(ValueError):
            m.choose_release([{'tag_name':'../../test','draft':False,'published_at':'2026-01-01T00:00:00Z'}])
    def test_check_update_is_read_only(self):
        old=m.RING.read_bytes()
        release={'tag_name':'v0.17.0','draft':False,'published_at':'2026-12-03T00:00:00Z','prerelease':False}
        with patch.object(m,'installed_revision',return_value='a'*40), patch.object(m,'github_json',side_effect=[[release],{'status':'ahead','ahead_by':30,'behind_by':0}]), patch.object(m,'cmd') as command:
            rec=m.check_updates()
            command.assert_not_called()
        self.assertEqual(rec['status'],'ahead')
        self.assertEqual(rec['ahead_by'],30)
        self.assertEqual(m.RING.read_bytes(),old)
        self.assertEqual(m.update_record(),rec)
    def test_unavailable_release_api(self):
        with patch.object(m,'installed_revision',return_value='a'*40), patch.object(m,'github_json',side_effect=OSError):
            self.assertEqual(m.check_updates()['status'],'unavailable')
        self.assertTrue(m.confirmed())
    def test_no_installed_revision_no_compare(self):
        release={'tag_name':'v0.17.0','draft':False,'published_at':'2026-12-03T00:00:00Z'}
        with patch.object(m,'installed_revision',return_value=''), patch.object(m,'github_json',return_value=[release]) as api:
            self.assertEqual(m.check_updates()['status'],'unknown')
            self.assertEqual(api.call_count,1)
    def test_update_panel_does_not_offer_install(self):
        with patch.object(m,'installed_revision',return_value='a'*40):
            page=m.updates_panel(lambda *a:'check button')
        self.assertIn('Рабочее ядро не обновляется',page)
        self.assertNotIn('value="activate"',page)
        self.assertIn('check button',page)


    def test_stats_schema_and_key_id(self):
        import hashlib
        kid=m.key_id('a'*64)
        self.assertEqual(kid,hashlib.sha256(bytes.fromhex('a'*64)).hexdigest()[:16])
        stats={'link':'up','keys':{kid:{'up':10,'down':20}},'total':{'up':10,'down':20}}
        self.assertEqual(m.validate_stats(stats),stats)
        self.assertEqual(m.traffic_total(stats['total']),30)
    def test_stats_rejects_bad_totals_and_key(self):
        stats={'link':'up','keys':{'a'*16:{'up':10,'down':20}},'total':{'up':11,'down':20}}
        self.assertIsNone(m.validate_stats(stats))
        stats['total']['up']=10
        stats['keys']={'a'*64:{'up':10,'down':20}}
        self.assertIsNone(m.validate_stats(stats))
    def test_stats_missing_is_not_zero(self):
        self.assertEqual(m.byte_label(None),'—')
        self.assertEqual(m.byte_label(0),'0 Б')
        page=m.dashboard(m.load(),None,{'vpn_active':True})
        self.assertIn('Статистика недоступна',page)
        self.assertNotIn('Доступен',page)
        self.assertIn('С трафиком · 5 мин',page)
    def test_dashboard_actual_traffic(self):
        stats={'link':'up','keys':{},'total':{'up':1000000000,'down':2000000000}}
        ks={'link':'up','keys':{},'total':{'up':100000000,'down':200000000}}
        reserve={'configured':True,'running':True,'stats':ks,'sync':None}
        page=m.dashboard(m.load(),stats,{'vpn_active':True},reserve=reserve)
        self.assertEqual(page.count('Доступен'),2)
        self.assertNotIn('3,0 ГБ',page)
        self.assertNotIn('за сутки',page)
        table=m.home_traffic_panel(stats,reserve,({'hist1':'11 Б','hist7':'22 Б'},[]),({'ktalk_hist1':'33 Б','ktalk_hist7':'44 Б'},[]))
        self.assertIn('<tr><th scope="row">МТС</th><td><strong data-live="hist1">11 Б</strong></td><td><strong data-live="hist7">22 Б</strong></td><td><strong data-live="traffic">3,0 ГБ</strong></td></tr>',table)
        self.assertIn('<tr><th scope="row">Толк</th><td><strong data-live="ktalk_hist1">33 Б</strong></td><td><strong data-live="ktalk_hist7">44 Б</strong></td><td><strong data-live="ktalk_traffic">300,0 МБ</strong></td></tr>',table)
        self.assertIn('aria-label="Всего с запуска ядра">Всего',table)
        self.assertIn('aria-label="Сегодня, UTC">Сегодня',table)
        self.assertNotIn('Всего — с запуска ядра',table)
        self.assertNotIn('<small>UTC</small>',table)
        empty=m.home_traffic_panel(None,None,({'hist1':'—','hist7':'—'},[]),({'ktalk_hist1':'—','ktalk_hist7':'—'},[]))
        self.assertEqual(empty.count('>—</strong>'),6)
    def test_home_two_independent_activity_counts_and_room_states(self):
        doc=m.load()
        owner=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{},'total':{'up':0,'down':0}}
        reserve={'configured':True,'running':True,'stats':stats,'sync':None}
        page=m.dashboard(doc,stats,{'vpn_active':True},lambda:{owner},reserve,lambda:set())
        self.assertIn('data-live="recent_count">1',page)
        self.assertIn('data-live="ktalk_recent_count">0',page)
        self.assertEqual(page.count('class="home-availability"'),1)
        self.assertEqual(page.count('class="home-availability-row"'),2)
        self.assertEqual(page.count('Доступен'),2)
        page=m.dashboard(doc,None,{'vpn_active':True},lambda:None,None,lambda:{owner})
        self.assertIn('data-live="recent_count">—',page)
        self.assertIn('data-live="ktalk_recent_count">1',page)
        self.assertNotIn('Доступен',page)
    def test_compact_access_distinguishes_room_and_key_confirmation(self):
        room=m.STATE/'ktalk.room'; room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        stats=self.reserve_stats(ids=[m.key_id(self.owner['key']),m.key_id(self.guest['key'])])
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':False}),patch.object(m,'read_stats',return_value=stats):
            for sync,label,cls in ((True,'Ключи подтверждены','good'),(False,'Толк: ключи не совпадают','warn'),(None,'МТС подтверждены · Толк не проверен','muted')):
                reserve={'configured':True,'running':True,'stats':stats,'sync':sync}
                with patch.object(m,'reserve_snapshot',return_value=reserve):
                    page=m.page('csrf')
                card=page.split('<section class="sync carrier-status-card">',1)[1].split('</section>',1)[0]
                self.assertEqual(card.count('Доступен'),2)
                self.assertIn('data-live="bundle_sync" class="'+cls+'"',page)
                self.assertNotIn('data-live="bundle_sync"',card)
                self.assertNotIn('<summary>Подробнее</summary>',card)
                self.assertEqual('<div class="sync-result" role="status" hidden>' in card,cls!='warn')
                self.assertIn('>'+label+'</strong>',card)
                self.assertNotIn('data-live="ktalk_sync_short"',card)
                self.assertNotIn('автоматически переподключается',card)
                self.assertNotIn('раз в минуту',card)
                self.assertEqual(card.count('Синхронизировать ключи'),1)
                self.assertEqual(m.live_values(stats,{},True,reserve,True)['values']['bundle_sync'],label)
                self.assertEqual(m.live_values(stats,{},True,reserve,True)['values']['bundle_sync_tone'],cls)
        self.assertEqual(m.reserve_sync_short(None),'Ключи: нет данных')
    def test_shared_key_status_never_claims_unverified_reserve(self):
        for mts in (True,False,None):
            for ktalk in (True,False,None):
                reserve={'configured':True,'sync':ktalk}
                label,tone=m.shared_key_status(mts,reserve)
                self.assertEqual(tone=='good',mts is True and ktalk is True,(mts,ktalk,label))
                if mts is False or ktalk is False: self.assertEqual(tone,'warn',(mts,ktalk,label))
        self.assertEqual(m.shared_key_status(True,{'configured':False,'sync':None}),('МТС подтверждены · Толк не настроен','muted'))
        self.assertEqual(m.shared_key_status(True,None),('МТС подтверждены · Толк не проверен','muted'))
        self.assertEqual(m.shared_key_status(None,None),('Ключи не проверены','muted'))
    def test_pending_invalidates_cached_key_confirmation_without_losing_stats(self):
        self.addCleanup(setattr,m,'SNAPSHOT',m.SNAPSHOT)
        stats=self.reserve_stats(ids=[m.key_id(self.owner['key']),m.key_id(self.guest['key'])])
        reserve={'configured':True,'running':True,'stats':stats,'sync':True}
        m.publish_snapshot(stats,{},reserve=reserve,mts_sync=True)
        self.assertEqual(m.telemetry()['values']['bundle_sync'],'Ключи подтверждены')
        m.record_pending()
        data=m.telemetry()
        self.assertEqual(data['values']['bundle_sync'],'Ключи не проверены')
        self.assertTrue(data['available'])
        self.assertTrue(data['ktalk_available'])
    def test_resources_have_explicit_units(self):
        page=m.resource_panel({'ram_used':1000000000,'ram_total':4000000000,'load':0.5,'cores':2,'uptime':86400})
        self.assertIn('1,0 ГБ / 4,0 ГБ',page)
        self.assertIn('0.5 / 2 CPU',page)
        self.assertIn('1 д 0 ч',page)
    def test_dashboard_navigation_and_pending_feedback(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        for fragment in ('1.3.33 ·','href="#home"','href="#access"','href="#traffic"','href="#system"','Выполняется…','Отпечаток:'):
            self.assertIn(fragment,page)
        self.assertNotIn(self.owner['key'],page)


    def test_live_values_only_exposes_fingerprints_and_totals(self):
        kid=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{kid:{'up':10,'down':20}},'total':{'up':10,'down':20}}
        result=m.live_values(stats,{},True)
        self.assertEqual(result['users'],{kid:'30 Б'})
        self.assertEqual(result['values']['traffic'],'30 Б')
        self.assertTrue(result['healthy'])
        self.assertNotIn(self.owner['key'],json.dumps(result))
    def test_live_unavailable_clears_counters(self):
        result=m.live_values(None,{},True)
        self.assertFalse(result['available'])
        self.assertEqual(result['values']['traffic'],'—')
        self.assertEqual(result['users'],{})
    def test_live_page_does_not_reload_or_poll_hidden(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        for fragment in ('/?view=snapshot','document.hidden','60000','data-live="traffic"','data-user=','visibilitychange'):
            self.assertIn(fragment,page)
        self.assertNotIn('location.reload()',page)
        self.assertNotIn('home-pull-feedback',page)
        self.assertIn('overscroll-behavior-y:auto',page)


    def sample(self,up,down,stamp,epoch='a'*32):
        kid=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{kid:{'up':up,'down':down}},'total':{'up':up,'down':down}}
        return m.history_sample(stats,epoch,stamp)
    def test_history_initial_baseline_and_delta(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.sample(110,225,stamp+60)
        result=m.history_summary(stamp+60)
        self.assertEqual(result['periods'][1]['up'],10)
        self.assertEqual(result['periods'][7]['down'],25)
        self.assertEqual(result['periods'][30]['gaps'],1)
        self.assertEqual(result['days'][-1]['bytes'],35)
        self.assertIsNone(result['days'][0]['bytes'])
    def test_history_restart_does_not_double_count(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.sample(110,230,stamp+60)
        self.sample(3,5,stamp+120,'b'*32)
        self.sample(6,9,stamp+180,'b'*32)
        result=m.history_summary(stamp+180)
        self.assertEqual(result['periods'][1]['up'],16)
        self.assertEqual(result['periods'][1]['down'],39)
        self.assertEqual(result['periods'][1]['gaps'],2)
    def test_history_same_epoch_reset_rebases(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.sample(10,20,stamp+60)
        self.sample(11,25,stamp+120)
        result=m.history_summary(stamp+120)
        self.assertEqual(result['periods'][1]['up'],1)
        self.assertEqual(result['periods'][1]['down'],5)
        self.assertEqual(result['periods'][1]['gaps'],2)
    def test_history_duplicate_or_old_sample_ignored(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.assertFalse(self.sample(110,220,stamp))
        self.assertFalse(self.sample(110,220,stamp-1))
        self.sample(120,240,stamp+60)
        self.assertEqual(m.history_summary(stamp+60)['periods'][1]['up'],20)
    def test_history_retention_and_day_boundary(self):
        stamp=1796990400
        self.sample(0,0,stamp)
        self.sample(10,20,stamp+60)
        later=stamp+91*86400
        self.sample(20,40,later)
        db=m.history_db()
        try:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM daily').fetchone()[0],1)
        finally: db.close()
        self.assertEqual(m.history_summary(later)['periods'][7]['observed'],1)
        self.assertEqual(m.history_summary(later)['periods'][1]['gaps'],1)
    def test_history_unavailable_does_not_create_database(self):
        with patch.object(m,'read_stats',return_value=None):
            self.assertFalse(m.collect_history())
        self.assertFalse((m.STATE/'traffic.sqlite3').exists())
        self.assertEqual(m.history_summary()['periods'],{})
    def test_history_rejects_process_change_during_read(self):
        with patch.object(m,'identity',side_effect=[IDENT,{'pid':'124','invocation':'b'*32}]), patch.object(m,'read_stats',return_value={'link':'up','keys':{},'total':{'up':0,'down':0}}):
            self.assertFalse(m.collect_history())
        self.assertFalse((m.STATE/'traffic.sqlite3').exists())
    def test_history_read_only_and_no_raw_keys(self):
        stamp=1796990400
        self.sample(0,0,stamp)
        self.sample(5,6,stamp+60)
        before=(m.STATE/'traffic.sqlite3').read_bytes()
        m.history_summary(stamp+60)
        self.assertEqual((m.STATE/'traffic.sqlite3').read_bytes(),before)
        self.assertNotIn(self.owner['key'].encode(),before)
        self.assertIn('История · МТС',m.history_panel())


    def test_online_legacy_is_unknown_not_offline(self):
        stats={'link':'up','keys':{},'total':{'up':0,'down':0}}
        self.assertIsNone(m.online_counts(stats))
        self.assertEqual(m.live_values(stats,{},True)['values']['online'],'—')
        self.assertEqual(m.online_label(None,'a'*16),'Статус неизвестен')
    def test_online_counts_distinct_keys(self):
        owner=m.key_id(self.owner['key'])
        guest=m.key_id(self.guest['key'])
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{owner:2,guest:1}}
        live=m.live_values(stats,{},True)
        self.assertEqual(live['values']['online'],'2')
        self.assertEqual(live['sessions'][owner],2)
        self.assertEqual(m.online_label(live['sessions'],owner),'Онлайн · 2 сесс.')
    def test_online_empty_snapshot_is_zero(self):
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{}}
        self.assertEqual(m.live_values(stats,{},True)['values']['online'],'0')
        self.assertEqual(m.online_label({},'a'*16),'Офлайн')
    def test_online_down_or_invalid_snapshot_is_unknown(self):
        for stats in ({'link':'down','sessions':{'a'*16:1}},{'link':'up','sessions':{'a'*64:1}},{'link':'up','sessions':{'a'*16:True}},{'link':'up','sessions':{'a'*16:0}}):
            self.assertIsNone(m.online_counts(stats))
    def test_online_is_unknown_if_service_stopped(self):
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{'a'*16:1}}
        self.assertIsNone(m.live_values(stats,{},False)['sessions'])
    def test_carrier_signal_does_not_infer_online_from_traffic(self):
        kid=m.key_id(self.owner['key'])
        cases=((None,{kid},'Трафик за 5 мин','good'),({}, {kid},'Трафик за 5 мин','good'),
               ({kid:1},{kid},'Онлайн','good'),({kid:1},None,'Онлайн','good'),
               ({},set(),'Нет сессии','muted'),(None,set(),'Онлайн не проверен','muted'),
               (None,None,'Онлайн не проверен','muted'))
        for sessions,recent,label,tone in cases:
            signal=m.carrier_signal(kid,sessions,recent)
            self.assertEqual((signal['label'],signal['tone']),(label,tone))
        self.assertIsNone(m.online_counts({'link':'up','sessions':{kid:0}}))
        self.assertEqual(m.carrier_signal(kid,m.online_counts({'link':'up','sessions':{kid:0}}),None)['label'],'Онлайн не проверен')
    def test_recent_carrier_history_is_independent_and_telemetry_matches(self):
        now=1796990400; owner=m.key_id(self.owner['key']); guest=m.key_id(self.guest['key'])
        def stats(k,up,down,sessions=None):
            d={'link':'up','keys':{k:{'up':up,'down':down}},'total':{'up':up,'down':down}}
            if sessions is not None: d['sessions']=sessions
            return d
        self.assertIsNone(m.recent_activity(now,'ktalk'))
        m.history_sample(stats(owner,100,200),'a'*32,now)
        m.history_sample(stats(guest,10,20),'b'*32,now,'ktalk')
        mts=stats(owner,105,200); ks=stats(guest,14,20)
        m.history_sample(mts,'a'*32,now+60)
        m.history_sample(ks,'b'*32,now+60,'ktalk')
        self.assertEqual(m.recent_activity(now+60),{owner})
        self.assertEqual(m.recent_activity(now+60,'ktalk'),{guest})
        reserve={'configured':True,'running':True,'stats':ks,'sync':None}
        self.addCleanup(setattr,m,'SNAPSHOT',m.SNAPSHOT)
        m.publish_snapshot(mts,{},reserve=reserve)
        with patch.object(m.time,'time',return_value=now+60):
            payload=m.combined_telemetry()
        states=payload['carrier_states']
        self.assertEqual(states[owner]['mtslink']['label'],'Трафик за 5 мин')
        self.assertEqual(states[owner]['ktalk']['label'],'Онлайн не проверен')
        self.assertEqual(states[guest]['ktalk']['label'],'Трафик за 5 мин')
        self.assertEqual(states[guest]['mtslink']['label'],'Онлайн не проверен')
        self.assertEqual(payload['live']['users'],{owner:'305 Б'})
        self.assertEqual(payload['live']['ktalk_users'],{guest:'34 Б'})
        self.assertNotIn(self.owner['key'],json.dumps(payload));self.assertNotIn(self.guest['key'],json.dumps(payload))
        self.assertIsNone(m.recent_activity(now+241,'ktalk'))
        doc=m.load();doc['users'][1]['active']=False;m.save(doc)
        with patch.object(m.time,'time',return_value=now+60):
            self.assertNotIn(guest,m.combined_telemetry()['carrier_states'])
    def test_online_ui_uses_owner_fingerprint_not_key(self):
        kid=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{kid:1}}
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=stats):
            page=m.page('csrf')
        self.assertIn('data-carrier-state="mtslink" data-kid="'+kid+'"',page)
        self.assertIn('data-carrier-state="ktalk" data-kid="'+kid+'"',page)
        self.assertNotIn('Онлайн · 1 сесс.',page)
        self.assertNotIn(self.owner['key'],page)


    def test_default_route_lowest_metric(self):
        routes='Iface Destination Gateway Flags RefCnt Use Metric Mask\neth0 00000000 01000000 0003 0 0 10 00000000\neth1 00000000 01000000 0003 0 0 20 00000000\n'
        self.assertEqual(m.default_ipv4_interface(routes),'eth0')
        self.assertIsNone(m.default_ipv4_interface(routes.replace('0 20 00000000','0 10 00000000')))
    def test_network_month_baseline_delta_and_reboot(self):
        stamp=1796990400
        m.network_sample(('boot1:2:eth0','eth0',100,200),stamp)
        m.network_sample(('boot1:2:eth0','eth0',150,260),stamp+60)
        m.network_sample(('boot2:2:eth0','eth0',20,30),stamp+120)
        m.network_sample(('boot2:2:eth0','eth0',25,37),stamp+180)
        result=m.network_month(stamp+180)
        self.assertEqual((result['rx'],result['tx']),(55,67))
        self.assertEqual(result['gaps'],2)
    def test_network_counter_reset_rebases(self):
        stamp=1796990400
        m.network_sample(('boot1:2:eth0','eth0',100,200),stamp)
        m.network_sample(('boot1:2:eth0','eth0',10,20),stamp+60)
        m.network_sample(('boot1:2:eth0','eth0',15,27),stamp+120)
        self.assertEqual((m.network_month(stamp+120)['rx'],m.network_month(stamp+120)['tx']),(5,7))
    def test_network_and_vpn_history_are_independent(self):
        stamp=1796990400
        self.sample(0,0,stamp)
        m.network_sample(('boot1:2:eth0','eth0',100,200),stamp)
        self.sample(10,20,stamp+60)
        m.network_sample(('boot1:2:eth0','eth0',150,260),stamp+60)
        self.assertEqual(m.history_summary(stamp+60)['periods'][1]['up'],10)
        self.assertEqual(m.network_month(stamp+60)['rx'],50)
    def test_network_unavailable_does_not_create_history(self):
        with patch.object(m,'network_snapshot',return_value=None):
            self.assertFalse(m.collect_network())
        self.assertIsNone(m.network_month())
        self.assertFalse((m.STATE/'traffic.sqlite3').exists())
    def test_network_panel_disclaims_provider_quota(self):
        panel=m.network_panel()
        self.assertIn('Локальный ориентир, не квота Play2Go',panel)
        self.assertNotIn('<summary>О трафике VPS</summary>',panel)

    def test_pending_core_trial_blocks_key_mutations(self):
        old=m.RING.read_bytes()
        (m.STATE/'core-trial.json').write_text('{}')
        with self.assertRaises(ValueError): m.mutate('block',self.guest['id'],'')
        self.assertEqual(m.RING.read_bytes(),old)
    def test_pending_core_trial_visible(self):
        (m.STATE/'core-trial.json').write_text('{}')
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertIn('Пробное обновление ядра',page)
        self.assertNotIn('value="block"',page)

    def test_manifest_stays_same_origin(self):
        manifest=m.app_manifest()
        self.assertEqual(manifest['start_url'],'/#access')
        self.assertEqual(manifest['scope'],'/')
        self.assertEqual(manifest['display'],'standalone')
        self.assertEqual(manifest['background_color'],'#f6f6f6')
        self.assertEqual(manifest['theme_color'],'#f6f6f6')
        self.assertEqual({i['sizes'] for i in manifest['icons']},{'192x192','512x512'})
        self.assertEqual({i['purpose'] for i in manifest['icons']},{'any'})
        self.assertNotIn(self.owner['key'],json.dumps(manifest))
    def test_icon_png_dimensions(self):
        import struct,hashlib
        expected={192:'f0167640601e6f5e41927355dbc26db1c037a6bb26deae7d145cfe8c21d4667c',512:'ac97d132ea53eb22aca214bccd0c5f89ff0a52bdf61390550b52775c80d753bc'}
        for n in (192,512):
            icon=m.app_icon(n)
            self.assertEqual(hashlib.sha256(icon).hexdigest(),expected[n])
            self.assertEqual(icon[:8],b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack('>II',icon[16:24]),(n,n))
    def test_installable_page_no_offline_cache(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        for fragment in ('/?view=manifest','crossorigin="use-credentials"','beforeinstallprompt','viewport-fit=cover','aria-current'):
            self.assertIn(fragment,page)
        self.assertNotIn('serviceWorker.register',page)
        # Light appearance is fixed; no stale preference is read and no offline data is persisted.
        self.assertNotIn('localStorage',page)
        self.assertIn('<html lang="ru" data-theme="light">',page)
        self.assertNotIn('caches.open',page)

    def test_http_manifest_icons_and_telemetry_require_auth(self):
        import base64,http.client,threading
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler)
        srv.password='test-password'
        srv.csrf='test-csrf'
        worker=threading.Thread(target=srv.serve_forever,daemon=True)
        worker.start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        auth='Basic '+base64.b64encode(b'admin:test-password').decode()
        def request(path,authorized):
            conn=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            try:
                headers={'Host':'127.0.0.1:8790'}
                if authorized: headers['Authorization']=auth
                conn.request('GET',path,headers=headers)
                response=conn.getresponse()
                return response.status,dict(response.getheaders()),response.read()
            finally: conn.close()
        for path,ctype in (('/?view=manifest','application/manifest+json'),('/?view=icon192','image/png'),('/?view=telemetry','application/json; charset=utf-8'),('/?view=history','application/json; charset=utf-8'),('/?view=snapshot','application/json; charset=utf-8')):
            self.assertEqual(request(path,False)[0],401)
            with patch.object(m,'telemetry',return_value={'values':{},'sessions':None}):
                code,headers,body=request(path,True)
            self.assertEqual(code,200)
            self.assertEqual(headers['Content-Type'],ctype)
            self.assertEqual(headers['Cache-Control'],'no-store')
            self.assertIn("manifest-src 'self'",headers['Content-Security-Policy'])
            self.assertNotIn(self.owner['key'].encode(),body)

    def test_budget_is_unset_and_never_guessed(self):
        self.assertIsNone(m.budget_gb())
        v=m.network_values(None,None,0)
        self.assertEqual(v['budget_remaining'],'—')
        self.assertEqual(v['budget_percent'],'—')
    def test_budget_validation_persistence_and_clear(self):
        m.set_budget('3000')
        self.assertEqual(m.budget_gb(),3000)
        for bad in ('0','-1','1.2','100001','<script>'):
            with self.assertRaises(ValueError): m.set_budget(bad)
            self.assertEqual(m.budget_gb(),3000)
        m.set_budget('')
        self.assertIsNone(m.budget_gb())
    def test_budget_measured_only_and_overage(self):
        d={'rx':2000000000,'tx':3000000000,'gaps':1,'iface':'ens3','stamp':100}
        v=m.network_values(d,10,101)
        self.assertEqual(v['budget_remaining'],'5,0 ГБ')
        self.assertEqual(v['budget_percent'],'50,0 %')
        self.assertIn('Неполная история',v['net_note'])
        v=m.network_values(d,1,101)
        self.assertEqual(v['budget_remaining'],'0 Б')
        self.assertEqual(v['budget_percent'],'500,0 %')
        self.assertEqual(m.network_values(None,1,101)['budget_remaining'],'—')
    def test_history_telemetry_and_empty_chart(self):
        empty=m.history_telemetry()
        self.assertEqual(empty['widths'],[0]*7)
        self.assertEqual(empty['values']['hist1'],'—')
        stamp=1796990400
        self.sample(0,0,stamp)
        self.sample(5,6,stamp+60)
        m.network_sample(('boot:2:ens3','ens3',0,0),stamp)
        m.network_sample(('boot:2:ens3','ens3',10,20),stamp+60)
        with patch.object(m.time,'time',return_value=stamp+60):
            payload=m.history_telemetry()
        self.assertEqual(payload['values']['hist1'],'11 Б')
        self.assertEqual(payload['widths'][-1],100)
        self.assertEqual(payload['values']['net_total'],'30 Б')
        self.assertNotIn(self.owner['key'],json.dumps(payload))
    def test_history_page_refresh_and_budget_form(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        for fragment in ('/?view=snapshot','60000','data-history-bar="6"','data-live="net_total"','value="set_budget"','Нет данных'):
            self.assertIn(fragment,page)

    def test_activity_first_baseline_not_online(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.assertEqual(m.recent_activity(stamp),set())
        self.sample(110,200,stamp+60)
        kid=m.key_id(self.owner['key'])
        self.assertEqual(m.recent_activity(stamp+60),{kid})
        self.assertEqual(m.activity_values(m.load(),{kid})['recent_count'],'1')
        self.assertIsNone(m.recent_activity(stamp+241))
        for t in (120,180,240,300,360,420):
            self.sample(110,200,stamp+t)
        self.assertEqual(m.recent_activity(stamp+420),set())
    def test_activity_clears_on_reset_or_gap(self):
        stamp=1796990400
        self.sample(1,1,stamp)
        self.sample(2,2,stamp+60)
        self.assertTrue(m.recent_activity(stamp+60))
        self.sample(100,100,stamp+120,'b'*32)
        self.assertEqual(m.recent_activity(stamp+120),set())
        self.sample(101,101,stamp+180,'b'*32)
        self.assertTrue(m.recent_activity(stamp+180))
        self.sample(105,105,stamp+600,'b'*32)
        self.assertEqual(m.recent_activity(stamp+600),set())
    def test_activity_excludes_revoked_and_unknown_keys(self):
        doc=m.load()
        doc['users'][1]['active']=False
        owner=m.key_id(self.owner['key'])
        guest=m.key_id(self.guest['key'])
        v=m.activity_values(doc,{owner,guest,'f'*16})
        self.assertEqual(v['recent_count'],'1')
        self.assertEqual(v['activity'],{owner:'Недавний трафик'})
        self.assertEqual(m.activity_values(doc,None)['recent_count'],'—')
    def test_five_separate_screens(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        for screen in ('home','access','traffic','system','awg'):
            self.assertEqual(page.count('data-screen="'+screen+'"'),1)
        self.assertIn('liveSet(n,"hidden",n.dataset.screen!==name)',page)
        self.assertNotIn('data-session=',page)

    def test_browser_snapshot_reuses_minute_sample_without_core_calls(self):
        kid=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{kid:{'up':1,'down':2}},'total':{'up':1,'down':2}}
        with patch.object(m,'SNAPSHOT',None), patch.object(m.time,'monotonic',return_value=100), patch.object(m,'cmd') as cmd, patch.object(m,'read_stats') as read, patch.object(m,'server_resources') as res:
            m.publish_snapshot(stats,{'cores':2},stamp=90)
            for _ in range(5):
                d=m.telemetry()
                self.assertEqual(d['values']['traffic'],'3 Б')
                self.assertEqual(d['sample_age'],10)
            cmd.assert_not_called()
            read.assert_not_called()
            res.assert_not_called()
    def test_expired_or_failed_snapshot_is_not_healthy(self):
        stats={'link':'up','keys':{},'total':{'up':0,'down':0}}
        with patch.object(m,'SNAPSHOT',None), patch.object(m.time,'monotonic',return_value=200):
            m.publish_snapshot(stats,{},stamp=100)
            self.assertFalse(m.telemetry()['healthy'])
            self.assertIsNone(m.telemetry()['sample_age'])
            m.publish_snapshot(None,{},stamp=199)
            self.assertFalse(m.telemetry()['available'])
            self.assertFalse(m.telemetry()['healthy'])
    def test_collector_invalidates_snapshot_on_identity_change(self):
        stats={'link':'up','keys':{},'total':{'up':0,'down':0}}
        with patch.object(m,'SNAPSHOT',None), patch.object(m,'identity',side_effect=[IDENT,{'pid':'124','invocation':'b'*32}]), patch.object(m,'read_stats',return_value=stats), patch.object(m,'server_resources',return_value={}):
            self.assertFalse(m.collect_history(publish=True))
            self.assertFalse(m.telemetry()['available'])
    def test_page_reuses_diagnostic_and_compact_budget(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}) as diag, patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        diag.assert_called_once()
        self.assertIn('class="metrics triple"',page)
        self.assertIn('<details class="budget">',page)
        self.assertIn('REFRESH_MS=60000',page)
        self.assertIn('document.hidden',page)
        self.assertNotIn('fetch("/?view=telemetry"',page)
        self.assertNotIn('fetch("/?view=history"',page)

    def test_billing_settings_optional_and_private(self):
        self.assertEqual(m.billing_settings(),{'service':'','due':'','amount':''})
        m.set_billing(m.PLAY2GO_SERVICE_PREFIX+'123456','2027-01-15','560,50')
        self.assertEqual(m.billing_settings(),{'service':'123456','due':'2027-01-15','amount':'560.50'})
        self.assertEqual((m.STATE/'vps-billing.json').stat().st_mode & 0o777,0o600)
        self.assertNotIn('123456',m.RING.read_text())
    def test_billing_rejects_external_urls_and_invalid_fields(self):
        for service,due,amount in (('https://evil.example/123','',''),('123?next=x','',''),('123','2026-02-30',''),('123','','-1'),('123','','0'),('123','','<script>')):
            with self.assertRaises(ValueError): m.set_billing(service,due,amount)
        self.assertEqual(m.billing_settings()['service'],'')
    def test_billing_dates_and_expiry(self):
        from datetime import date
        d=m.parse_billing('123','2026-12-15','560')
        self.assertEqual(m.billing_label(d,date(2026,12,15)),('Продление VPS сегодня','warn'))
        self.assertEqual(m.billing_label(d,date(2026,12,16)),('Проверьте продление VPS','warn'))
        self.assertEqual(m.billing_label(d,date(2026,12,12))[1],'warn')
        self.assertEqual(m.billing_label(d,date(2026,12,9))[1],'muted')
    def test_billing_link_and_manual_labels(self):
        m.set_billing('123456','2027-01-15','560')
        panel=m.billing_panel('csrf')
        self.assertIn('href="'+m.PLAY2GO_SERVICE_PREFIX+'123456"',panel)
        self.assertIn('rel="noopener noreferrer"',panel)
        self.assertIn('560 ₽',panel)
        self.assertIn('15.01.2027',panel)
        self.assertNotIn('Не проверяется автоматически',panel)
        self.assertIn('value="renew_billing"',panel)
        self.assertNotIn('value="set_billing"',panel)
        self.assertNotIn('type="password"',panel)

    def test_personal_traffic_periods_isolate_keys(self):
        stamp=1796990400
        self.sample(100,200,stamp)
        self.sample(110,225,stamp+60)
        h=m.personal_history(m.load(),stamp+60)
        self.assertEqual(h[m.key_id(self.owner['key'])],{1:35,7:35,30:35})
        self.assertEqual(h[m.key_id(self.guest['key'])],{1:None,7:None,30:None})
        h=m.personal_history(m.load(),stamp+86400)
        self.assertEqual(h[m.key_id(self.owner['key'])],{1:None,7:35,30:35})
    def test_quick_copy_is_outside_details_and_owner_key_hidden(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertNotIn('class="quick-copy"',page)
        self.assertIn('Настройте обе комнаты',page)
        self.assertNotIn(self.owner['key'],page)
        self.assertIn('user_'+m.key_id(self.guest['key'])+'_7',page)
        room=m.STATE/'configured-ktalk.room'
        room.write_text('https://fixture.ktalk.ru/test-room')
        room.chmod(0o600)
        with patch.object(m,'KTALK_ROOM',room), patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'active',return_value=True), patch.object(m,'read_stats_raw',return_value=self.reserve_stats()):
            configured=m.page('csrf')
        self.assertIn('</details><div class="copy-grid"><div class="quick-copy">',configured)
        self.assertEqual(configured.count('class="quick-copy"'),2)
        self.assertEqual(configured.count('aria-label="Копировать ключ"'),2)
        self.assertIn('data-copy-id="'+self.owner['id']+'"',configured)
        self.assertIn('data-copy-id="'+self.guest['id']+'"',configured)
        self.assertNotIn(self.guest['key'],configured)
        self.assertNotIn('olcrtc-bundle://v1?mts=',configured)
        self.assertNotIn(self.owner['key'],configured)
        self.assertIn('user_'+m.key_id(self.guest['key'])+'_7',configured)
    def test_alerts_disabled_without_local_secret(self):
        import telegram_alerts as a
        with patch.object(a,'api') as api:
            self.assertFalse(a.tick(m.STATE,healthy=False))
            api.assert_not_called()
        self.assertFalse((m.STATE/'telegram-alert-state.json').exists())
    def test_alerts_dedup_retry_recovery_and_billing(self):
        import telegram_alerts as a
        from datetime import date
        config={'token':'123456:'+'x'*35,'chat':'12345'}
        a.write_private(m.STATE/'telegram-alerts.json',config)
        messages=[]
        def sender(c,msg): messages.append(msg)
        for _ in range(5): a.tick(m.STATE,healthy=False,sender=sender)
        self.assertEqual(len(messages),1)
        self.assertIn('недоступна',messages[-1])
        for _ in range(4): a.tick(m.STATE,healthy=True,sender=sender)
        self.assertEqual(len(messages),2)
        self.assertIn('восстановлена',messages[-1])
        bill={'due':'2027-01-15','service':'123456','amount':'500'}
        for _ in range(3): a.tick(m.STATE,billing=bill,today=date(2027,1,12),sender=sender)
        self.assertEqual(len(messages),3)
        self.assertIn('До продления: 3',messages[-1])
        self.assertIn('500 ₽',messages[-1])
        def fail(c,msg): raise RuntimeError('unavailable')
        a.tick(m.STATE,billing=bill,today=date(2027,1,16),sender=fail)
        a.tick(m.STATE,billing=bill,today=date(2027,1,16),sender=sender)
        self.assertEqual(len(messages),4)
        self.assertNotIn(config['token'],''.join(messages))
    def test_external_monitor_does_not_claim_vpn_health(self):
        import telegram_alerts as a
        a.write_private(m.STATE/'telegram-alerts.json',{'token':'123456:'+'x'*35,'chat':'12345','target':'192.0.2.1'})
        messages=[]
        for _ in range(3): a.tick(m.STATE,healthy=False,external=True,sender=lambda c,msg:messages.append(msg))
        self.assertEqual(len(messages),1)
        self.assertIn('HTTPS-порт',messages[0])
        self.assertNotIn('VPN-комнат',messages[0])
        self.assertFalse(a.tick(m.STATE,healthy=False))
    def test_alert_disk_threshold_and_hysteresis(self):
        import telegram_alerts as a
        a.write_private(m.STATE/'telegram-alerts.json',{'token':'123456:'+'x'*35,'chat':'12345'})
        messages=[]
        for disk in (86,87,86,82,79,79,79): a.tick(m.STATE,disk=disk,sender=lambda c,msg:messages.append(msg))
        self.assertEqual(len(messages),2)
        self.assertIn('85%',messages[0])
        self.assertIn('восстановлено',messages[1])

    def test_compact_ui_has_single_disclosure_and_cached_brand(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertIn('summary::-webkit-details-marker{display:none}',page)
        self.assertIn('.create-user summary::after,.user>details>summary::after{display:none}',page)
        self.assertIn('.quick-copy{border:0;padding:0;gap:2px}',page)
        self.assertNotIn('class="brand" aria-hidden="true"',page)
        self.assertNotIn('<header>',page)
        self.assertNotIn('id="install-app"',page)
        self.assertNotIn('Установить приложение',page)
        self.assertNotIn('class="user-chevron"',page)
        self.assertNotIn('.user>details[open]>summary>span:last-child{transform:',page)
        self.assertNotIn('.user>details>summary>span:last-child{flex:none}',page)
        self.assertIn('.user>details>summary>.username{flex:1;min-width:0;width:100%}',page)
        self.assertIn('<section class="create-user"><details><summary><span>Добавить пользователя</span>',page)
        self.assertNotIn('<span class="avatar">',page)
        self.assertIn('<span>Добавить пользователя</span>',page)
        self.assertNotIn(self.owner['key'],page)
        self.assertIs(m.app_icon(192),m.app_icon(192))
        self.assertIn('manager-switch-track',m.brand_svg())
        self.assertIn('transform="rotate(-28 50 50)"',m.brand_svg())
        self.assertIn('cx="65" cy="50" r="12.5" fill="#FFFFFF"',m.brand_svg())
        self.assertNotIn('filter=',m.brand_svg())
        self.assertNotIn('shadow',m.brand_svg())
        self.assertIn('.brand{border-radius:50%;background:none;box-shadow:none}',page)

    def test_five_day_payment_banner_and_one_reminder(self):
        import telegram_alerts as a
        from datetime import date
        d=m.parse_billing('123456','2027-01-02','560')
        self.assertFalse(m.billing_notice(d,date(2026,12,27))['visible'])
        self.assertTrue(m.billing_notice(d,date(2026,12,28))['visible'])
        self.assertIn('5 дней',m.billing_notice(d,date(2026,12,28))['text'])
        self.assertIsNone(a.billing_event(d,date(2026,12,27)))
        self.assertEqual(a.billing_event(d,date(2026,12,28))[0],a.billing_event(d,date(2027,1,2))[0])
        self.assertNotEqual(a.billing_event(d,date(2026,12,28))[0],a.billing_event(d,date(2027,1,3))[0])
        m.set_billing('123456','2027-01-02','560')
        with patch.object(m,'billing_notice',return_value=m.billing_notice(d,date(2026,12,28))):
            self.assertIn('id="payment-alert"><a href="'+m.PLAY2GO_SERVICE_PREFIX+'123456"',m.billing_banner())
        self.assertIn('560 ₽ / мес.',m.billing_panel())
        self.assertNotIn('type="date"',m.billing_panel())
    def test_home_payment_countdown_and_direct_link(self):
        from datetime import date
        d=m.parse_billing('123456','2027-01-02','560')
        with patch.object(m,'billing_notice',return_value=m.billing_notice(d,date(2026,12,15))):
            panel=m.home_billing_panel()
            self.assertIn('Через 18 дней',panel)
            self.assertIn('Оплачен до 02.01.2027 · 560 ₽ / мес.',panel)
            self.assertIn('href="'+m.PLAY2GO_SERVICE_PREFIX+'123456"',panel)
            self.assertNotIn('payment-soon',panel)
            self.assertIn('aria-label="Оплатить VPS" title="Оплатить VPS"',panel)
            self.assertIn('class="payment-chevron" viewBox="0 0 24 24"',panel)
            self.assertIn('stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"',panel)
            self.assertNotIn('>Оплатить</span>',panel)
        with patch.object(m,'billing_notice',return_value=m.billing_notice(d,date(2026,12,28))):
            self.assertIn('home-payment payment-soon',m.home_billing_panel())
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertIn('id="home-payment"',page)
        self.assertIn('id="home-payment-caption"',page)
        self.assertIn('REFRESH_MS=60000',page)
    def test_home_payment_first_lime_and_theme_controls(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertLess(page.index('id="home-payment"'),page.index('id="home"'))
        self.assertIn('.home-payment:not(.payment-soon){background:#D7FF3E;color:#24320f',page)
        self.assertIn('font-size:clamp(25px,6.6vw,32px)',page)
        self.assertNotIn('Оплатить ↗',page)
        self.assertNotIn('id="theme-toggle"',page)
        self.assertNotIn('data-theme-choice=',page)
        self.assertNotIn('<header>',page)
        self.assertIn('<html lang="ru" data-theme="light">',page)
        self.assertIn('name="theme-color" content="#f6f6f6"',page)
        self.assertIn('document.documentElement.dataset.theme="light"',page)
        self.assertNotIn('obhodus-manager-theme',page)
        self.assertIn('REFRESH_MS=60000',page)
    def test_release_layout_and_hidden_technical_copy(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertNotIn('<header>',page)
        self.assertNotIn('id="theme-toggle"',page)
        self.assertIn('Manager 1.3.33 · МТС / Толк',page)
        self.assertIn('class="home-traffic"',page)
        self.assertNotIn('class="today-card"',page)
        self.assertIn('data-live="hist1"',m.today_panel())
        self.assertIn('data-live="hist7"',m.today_panel())
        self.assertIn('class="screen-info chart-info"',page)
        self.assertIn('#home [data-live=state].good,#home [data-live=ktalk_state].good{display:block;align-self:auto;background:none;color:#b1e54b',page)
        self.assertIn('backdrop-filter:blur(8px)',page)
        self.assertIn('prefers-reduced-transparency',page)
        self.assertIn('.home-payment:not(.payment-soon){background:#D7FF3E;color:#24320f;border:0;box-shadow:none}',page)
        self.assertIn('--nav-active:#ECECEC',page)
        self.assertIn('#dock .manager-nav a[aria-current]{color:#131313}',page)
        self.assertIn('#home [data-live=state].good,#home [data-live=ktalk_state].good{color:#558017}',page)
        self.assertIn('REFRESH_MS=60000',page)
        self.assertNotIn('<summary>О трафике VPS</summary>',page)
        self.assertIn('<summary>О статистике</summary>',page)
        self.assertIn('safe-area-max-inset-bottom',page)
        self.assertIn('bottom:calc(env(safe-area-inset-bottom,0px) - var(--dock-safe-max))',page)
        self.assertIn('data-home-fits=yes',page)
        self.assertIn('/* CONTENT_SWIPE_START */',page)
        self.assertIn('function settleSwipe(g,commit)',page)
        self.assertIn('function activateScreen(name)',page)
        self.assertNotIn('location.reload()',page)
        self.assertIn('touch-action:pan-y pinch-zoom',page)
    def test_compact_stats_preserve_distinct_carrier_totals_periods_and_history(self):
        for provider,prefix,up,down in (('mtslink','',100,200),('ktalk','ktalk_',400,500)):
            vals={prefix+'hist1':'11 Б',prefix+'hist7':'22 Б',prefix+'hist30':'33 Б',prefix+'hist_stamp':'Замер: 01.01 00:00 UTC'}
            for i in range(7):
                vals[prefix+'hist_day'+str(i)]='01-0'+str(i+1)
                vals[prefix+'hist_bytes'+str(i)]='—' if i<6 else '11 Б'
            pair=(vals,[0]*6+[100])
            stats={'link':'up','keys':{},'total':{'up':up,'down':down}}
            page=m.carrier_stats_panel(provider,stats,pair)
            self.assertIn('data-provider="'+provider+'"',page)
            self.assertIn('data-live="'+prefix+'up">'+str(up)+' Б',page)
            self.assertIn('data-live="'+prefix+'down">'+str(down)+' Б',page)
            for n,value in ((1,'11 Б'),(7,'22 Б'),(30,'33 Б')):
                self.assertIn('data-live="'+prefix+'hist'+str(n)+'">'+value,page)
            self.assertNotIn('history-fold',page)
            self.assertNotIn('data-live="'+prefix+'hist_stamp"',page)
            unknown=m.carrier_stats_panel(provider,None,pair)
            self.assertIn('data-live="'+prefix+'up">—',unknown)
            self.assertIn('data-live="'+prefix+'down">—',unknown)
    def test_shared_daily_history_has_one_scale_and_preserves_unknown_zero(self):
        stamp=1796990400
        days=[(m.utc_day(stamp)-m.timedelta(days=i)).isoformat() for i in range(6,-1,-1)]
        def history(values):
            return {'periods':{},'days':[{'day':d,'bytes':n} for d,n in zip(days,values)],'last':None}
        mts=history([None,0,100,200,None,1000,20])
        ktalk=history([10,None,0,50,None,500,1])
        with patch.object(m,'history_summary',side_effect=[mts,ktalk]) as sample:
            mp,kp=m.shared_history_pairs(stamp)
        self.assertEqual(sample.call_count,2)
        self.assertEqual(mp[1],[0,0,10,20,0,100,2])
        self.assertEqual(kp[1],[1,0,0,5,0,50,.1])
        self.assertEqual(mp[0]['hist_scale_top'],'1,0 КБ')
        self.assertEqual(mp[0]['hist_scale_mid'],'500 Б')
        self.assertEqual(mp[0]['hist_bytes0'],'—')
        self.assertEqual(mp[0]['hist_bytes1'],'0 Б')
        self.assertEqual(kp[0]['ktalk_hist_bytes1'],'—')
        self.assertEqual(kp[0]['ktalk_hist_bytes2'],'0 Б')
        html=m.shared_history_chart(mp,kp)
        self.assertEqual(html.count('class="shared-day-row"'),7)
        self.assertEqual(html.count('class="chart-series-row"'),14)
        self.assertEqual(html.count('data-live="hist_day'),7)
        self.assertNotIn('data-live="ktalk_hist_day',html)
        self.assertIn('— нет данных · 0 Б — замерен ноль',html)
        self.assertEqual(html.count('data-chart-day='),7)
        self.assertEqual(html.count('aria-pressed="true"'),1)
        self.assertIn('data-kind="missing"',html)
        self.assertIn('data-kind="zero"',html)
        self.assertIn('data-kind="positive" style="height:100.0%"',html)
        self.assertIn('data-chart-selected="mts">20 Б',html)
        self.assertIn('data-chart-selected="ktalk">1 Б',html)
        self.assertIn('Дни UTC',html)
        self.assertIn('data-live="hist_stamp"',html)
        self.assertIn('data-live="ktalk_hist_stamp"',html)
    def test_nav_icons_use_shared_square_outline_and_avoid_squashed_gear(self):
        import xml.etree.ElementTree as ET
        for name in ('home','access','traffic','system'):
            root=ET.fromstring(m.nav_icon(name))
            self.assertEqual(root.attrib['viewBox'],'0 0 24 24')
            self.assertEqual(root.attrib['stroke-width'],'1.9')
            self.assertEqual(root.attrib['stroke-linecap'],'round')
            self.assertEqual(root.attrib['stroke-linejoin'],'round')
            self.assertNotIn('transform',m.nav_icon(name))
        self.assertEqual(m.nav_icon('system').count('<circle'),1)
        self.assertIn('cx="12" cy="12" r="3.4"',m.nav_icon('system'))
        self.assertEqual(m.nav_icon('access').count('<circle'),1)
        self.assertIn('cx="12" cy="7.5"',m.nav_icon('access'))
        self.assertEqual(m.nav_icon('home').count('<rect'),4)
        self.assertNotEqual(m.nav_icon('access'),m.ui_icon('access'))
    def test_lime_palette_contrast(self):
        def luminance(hexcolor):
            rgb=[int(hexcolor[i:i+2],16)/255 for i in (0,2,4)]
            linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
            return sum(c*k for c,k in zip(linear,(.2126,.7152,.0722)))
        def contrast(a,b):
            x,y=sorted((luminance(a),luminance(b)));return (y+.05)/(x+.05)
        for a,b in (('24320f','D7FF3E'),('24320f','C6E63A'),('385a12','ffffff'),('35651d','ffffff'),('558017','fcfcfc'),('555555','f2f2f2')):
            self.assertGreaterEqual(contrast(a,b),4.5)
        self.assertGreaterEqual(contrast('5c821c','e8eddc'),3)
        self.assertGreaterEqual(contrast('6fa000','ffffff'),3)
        self.assertGreaterEqual(contrast('5f7c15','D7FF3E'),3)
        self.assertGreaterEqual(contrast('598200','ffffff'),4.5)
        self.assertGreaterEqual(contrast('818f56','D7FF3E'),3)
        self.assertGreaterEqual(contrast('3d591c','D7FF3E'),4.5)
        self.assertGreaterEqual(contrast('131313','ececec'),4.5)
    def test_sales_flow_style_icon_only_dock_is_accessible(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        nav=page.split('<nav class="manager-nav" aria-label="Разделы">',1)[1].split('</nav>',1)[0]
        self.assertEqual(nav.count('<a href='),5)
        self.assertNotIn('<small>',nav)
        for key,label in (('home','Главная'),('access','Доступ'),('traffic','Статистика'),('system','Система'),('awg','AmneziaWG')):
            self.assertIn('href="#'+key+'" aria-label="'+label+'" title="'+label+'"',nav)
        self.assertIn('width:min(100%,316px)',page)
        self.assertIn('min-height:44px;border-radius:24px',page)
        self.assertIn('width:22px;height:22px;stroke-width:1.9',page)
        self.assertIn('nav-selection',nav)
    def test_navigation_scoped_to_screens_and_shared_page_history(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None), patch.object(m,'history_summary',wraps=m.history_summary) as hist, patch.object(m,'recent_activity',wraps=m.recent_activity) as recent:
            page=m.page('csrf')
        self.assertEqual(hist.call_count,2)
        self.assertEqual(hist.call_args_list[1].args[1],'ktalk')
        self.assertEqual(recent.call_count,2)
        self.assertEqual(recent.call_args_list[1].args[1],'ktalk')
        self.assertIn('querySelectorAll("main > div[data-screen]")',page)
        self.assertIn('document.documentElement.dataset.activeScreen=name',page)
        self.assertNotIn('document.documentElement.dataset.screen=name',page)
        self.assertNotIn('NAV_REFRESH_MS=10000',page)
        self.assertIn('function queueSwipe(g,dx)',page)
        self.assertIn('function flushDeferredLive()',page)
        self.assertIn('liveAbort.abort()',page)
        self.assertIn('history.pushState(null,"",hash)',page)
        self.assertIn('window.addEventListener("popstate",navState)',page)
        self.assertIn(':root[data-active-screen=home] .payment-alert',page)
    def test_separate_carrier_history_preserves_original_database(self):
        stamp=1796990400
        kid=m.key_id(self.owner['key'])
        def stats(up,down): return {'link':'up','keys':{kid:{'up':up,'down':down}},'total':{'up':up,'down':down}}
        m.history_sample(stats(100,200),'a'*32,stamp)
        m.history_sample(stats(120,250),'a'*32,stamp+60)
        old=m.history_path().read_bytes()
        m.history_sample(stats(500,700),'b'*32,stamp,'ktalk')
        self.assertEqual(m.history_summary(stamp,'ktalk')['periods'][1]['up'],0)
        m.history_sample(stats(510,740),'b'*32,stamp+60,'ktalk')
        m.history_sample(stats(2,3),'c'*32,stamp+120,'ktalk')
        m.history_sample(stats(8,9),'c'*32,stamp+180,'ktalk')
        self.assertFalse(m.history_sample(stats(8,9),'c'*32,stamp+180,'ktalk'))
        self.assertEqual(m.history_path().read_bytes(),old)
        self.assertEqual(m.history_summary(stamp+180)['periods'][1]['up'],20)
        result=m.history_summary(stamp+180,'ktalk')['periods'][1]
        self.assertEqual((result['up'],result['down']),(18,49))
        self.assertEqual(m.personal_history(m.load(),stamp+180)[kid][1],70)
        self.assertEqual(m.personal_history(m.load(),stamp+180,'ktalk')[kid][1],67)
        with patch.object(m.time,'time',return_value=stamp+180):
            payload=m.history_telemetry()
        self.assertEqual(payload['values']['hist1'],'70 Б')
        self.assertEqual(payload['values']['ktalk_hist1'],'67 Б')
        self.assertEqual(payload['values']['ktalk_user_'+kid+'_1'],'67 Б')
        self.assertEqual(len(payload['ktalk_widths']),7)
    def test_ktalk_history_invalid_epoch_never_invents_traffic(self):
        kid=m.key_id(self.owner['key'])
        stats={'link':'up','keys':{kid:{'up':500,'down':700}},'total':{'up':500,'down':700}}
        room=m.STATE/'configured-ktalk.room'; room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        reserve={'configured':True,'running':True,'stats':stats,'sync':True}
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m,'reserve_worker_epoch',side_effect=['a'*32,'b'*32]):
            self.assertIsNone(m.collect_reserve_history()['stats'])
        self.assertFalse(m.history_path('ktalk').exists())
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m,'reserve_worker_epoch',return_value=None):
            self.assertEqual(m.collect_reserve_history()['stats'],stats)
        self.assertFalse(m.history_path('ktalk').exists())
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m,'reserve_worker_epoch',return_value='c'*32),patch.object(m.time,'time',return_value=1796990400):
            self.assertEqual(m.collect_reserve_history()['stats'],stats)
        self.assertEqual(m.history_summary(1796990400,'ktalk')['periods'][1]['up'],0)
    def test_actual_reserve_worker_epoch_tracks_child_replacement(self):
        self.assert_actual_reserve_worker_epoch('olcrtc-ktalk-stats')
    def test_actual_dns_worker_comm_and_history(self):
        self.assert_actual_reserve_worker_epoch('olcrtc-ktalk-dns',verify_history=True)
    def assert_actual_reserve_worker_epoch(self,program_name,verify_history=False):
        import subprocess,sys,time
        program='''import ctypes,subprocess,sys
def child():
    code="import ctypes,time; ctypes.CDLL(None).prctl(15,ctypes.c_char_p("+repr(sys.argv[1].encode())+"),0,0,0); time.sleep(20)"
    return subprocess.Popen([sys.executable,'-c',code])
p=child()
try:
    print(p.pid,flush=True)
    for line in sys.stdin:
        if line.strip()!='next': break
        p.terminate(); p.wait(); p=child(); print(p.pid,flush=True)
finally:
    p.terminate(); p.wait()
'''
        supervisor=subprocess.Popen([sys.executable,'-c',program,program_name],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        try:
            child=supervisor.stdout.readline().strip()
            self.assertTrue(child.isdigit())
            value=type('R',(),{'returncode':0,'stdout':f'MainPID={supervisor.pid}\nInvocationID='+('a'*32)+'\n'})()
            with patch.object(m,'cmd',return_value=value):
                def wait_epoch():
                    for _ in range(80):
                        result=m.reserve_worker_epoch()
                        if result: return result
                        time.sleep(.025)
                    self.fail('Worker epoch unavailable')
                first=wait_epoch(); self.assertEqual(m.reserve_worker_epoch(),first)
                self.assertEqual((Path('/proc')/child/'comm').read_text().strip(),program_name[:15])
                if verify_history:
                    room=m.STATE/'dns-ktalk.room'; room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
                    kid=m.key_id(self.owner['key'])
                    def collect(up,down,stamp):
                        stats={'link':'up','keys':{kid:{'up':up,'down':down}},'total':{'up':up,'down':down}}
                        reserve={'configured':True,'running':True,'stats':stats,'sync':True}
                        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m.time,'time',return_value=stamp):
                            self.assertEqual(m.collect_reserve_history()['stats'],stats)
                    stamp=1796990400
                    collect(100,50,stamp); collect(115,70,stamp+60)
                    summary=m.history_summary(stamp+60,'ktalk')['periods'][1]
                    self.assertEqual((summary['up'],summary['down']),(15,20))
                supervisor.stdin.write('next\n'); supervisor.stdin.flush()
                self.assertTrue(supervisor.stdout.readline().strip().isdigit())
                second=wait_epoch(); self.assertNotEqual(first,second)
                if verify_history:
                    collect(3,4,stamp+120)
                    summary=m.history_summary(stamp+120,'ktalk')['periods'][1]
                    self.assertEqual((summary['up'],summary['down']),(18,24))
                    self.assertFalse(m.history_path('mtslink').exists())
        finally:
            supervisor.stdin.write('stop\n'); supervisor.stdin.flush(); supervisor.wait(timeout=5)
            supervisor.stdin.close(); supervisor.stdout.close()
    def test_per_key_traffic_separate_and_known_zero(self):
        kid=m.key_id(self.owner['key']); other=m.key_id(self.guest['key'])
        mts={'link':'up','keys':{kid:{'up':20,'down':30}},'total':{'up':20,'down':30}}
        k={'link':'up','keys':{kid:{'up':7,'down':3}},'total':{'up':7,'down':3},'ring_key_ids':[kid,other]}
        d=m.live_values(mts,{},True,{'configured':True,'running':True,'stats':k,'sync':True})
        self.assertEqual(d['users'][kid],'50 Б')
        self.assertEqual(d['ktalk_users'][kid],'10 Б')
        self.assertEqual(d['ktalk_users'][other],'0 Б')
        self.assertEqual(d['values']['traffic'],'50 Б')
        self.assertEqual(d['values']['ktalk_traffic'],'10 Б')
        independent=m.live_values(None,{},True,{'configured':True,'running':True,'stats':k,'sync':True})
        self.assertFalse(independent['available']); self.assertTrue(independent['ktalk_available']); self.assertTrue(independent['ktalk_healthy'])
        self.assertEqual(independent['ktalk_users'][kid],'10 Б')
        self.assertIsNone(m.key_traffic(dict(k,ring_key_ids=['bad']),other))
    def test_shared_key_rotate_block_enable_delete_consistency(self):
        room=m.STATE/'ktalk.room'; room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        uid=self.guest['id']; original=self.guest['key']
        def action(name,ack_row):
            with patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()),patch.object(m,'journal_entries',return_value=[ack_row]),patch.object(m,'active',return_value=True):
                m.mutate(name,uid,'')
        action('rotate',ack(2,1,1,0))
        user=m.load()['users'][1]; new=user['key']
        self.assertNotEqual(new,original); self.assertEqual(m.load()['users'][0],self.owner)
        self.assertNotIn(original,m.RING.read_text().splitlines()[2:])
        with patch.object(m,'KTALK_ROOM',room),patch.object(m,'active',return_value=True),patch.object(m,'read_stats_raw',return_value=self.reserve_stats()):
            self.assertEqual(m.create_for_carrier('mtslink',uid,user['name']),'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#'+new+'$LTE-MTS-Permanent')
            self.assertEqual(m.create_for_carrier('ktalk',uid,user['name']),'olcrtc://ktalk?datachannel@https://fixture.ktalk.ru/test-room#'+new+'$LTE-KTalk-Permanent')
        action('block',ack(1,0,1,0))
        self.assertFalse(m.load()['users'][1]['active']); self.assertNotIn(new,m.RING.read_text().splitlines()[2:])
        self.assertIsNone(m.ktalk_link(m.load(),m.load()['users'][1],'https://fixture.ktalk.ru/test-room'))
        action('enable',ack(2,1,0,0))
        self.assertEqual(m.load()['users'][1]['key'],new)
        action('delete',ack(1,0,1,0))
        self.assertEqual(m.load()['users'],[self.owner])
        self.assertEqual(m.RING.read_text().splitlines()[2:],[self.owner['key']])
        self.assertTrue(m.confirmed())
    def test_calendar_renewal_and_stale_form(self):
        import telegram_alerts as alerts
        from datetime import date
        m.set_billing('123456','2027-01-02','560')
        ring=m.RING.read_bytes()
        self.assertEqual(m.next_billing_due('2026-12-31'),'2027-01-31')
        self.assertEqual(m.next_billing_due('2027-01-31'),'2027-02-28')
        self.assertEqual(m.next_billing_due('2028-01-31'),'2028-02-29')
        self.assertEqual(m.billing_notice()['renew_to'],'2027-02-02')
        self.assertTrue(m.renew_billing('2027-01-02'))
        self.assertFalse(m.renew_billing('2027-01-02'))
        self.assertFalse(m.renew_billing('invalid'))
        d=m.billing_settings()
        self.assertEqual(d,{'service':'123456','due':'2027-02-02','amount':'560'})
        self.assertEqual(m.RING.read_bytes(),ring)
        self.assertIsNone(alerts.billing_event(d,date(2027,1,2)))
        self.assertIsNotNone(alerts.billing_event(d,date(2027,1,28)))
    def test_renewal_requires_config_and_no_automatic_rollover(self):
        self.assertFalse(m.renew_billing(''))
        m.set_billing('123456','2027-01-02','560')
        from datetime import date
        self.assertTrue(m.billing_notice(today=date(2027,1,3))['visible'])
        self.assertEqual(m.billing_settings()['due'],'2027-01-02')
        self.assertIn('data-renew-to="2027-02-02"',m.billing_panel('csrf'))
    def test_final_visual_overrides(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        self.assertIn('.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{color:#202c24}',page)
        self.assertNotIn('>Об активности<',page)
        self.assertNotIn('>О сроке оплаты<',page)
        self.assertIn('Оплата уже выполнена?',page)
    def test_http_renewal_auth_csrf_and_replay(self):
        import base64,http.client,threading
        from urllib.parse import urlencode
        m.set_billing('123456','2027-01-02','560')
        ring=m.RING.read_bytes()
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler)
        srv.password='test-password'
        srv.csrf='test-csrf'
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        def submit(authorized,csrf):
            conn=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            try:
                headers={'Host':'127.0.0.1:8790','Content-Type':'application/x-www-form-urlencoded'}
                if authorized: headers['Authorization']='Basic '+base64.b64encode(b'admin:test-password').decode()
                conn.request('POST','/',urlencode({'action':'renew_billing','id':'2027-01-02','csrf':csrf}),headers)
                res=conn.getresponse()
                status,location=res.status,res.getheader('Location')
                res.read()
                return status,location
            finally: conn.close()
        self.assertEqual(submit(False,'test-csrf')[0],401)
        self.assertEqual(submit(True,'wrong')[0],403)
        self.assertEqual(m.billing_settings()['due'],'2027-01-02')
        self.assertEqual(submit(True,'test-csrf'),(303,'/#system'))
        self.assertEqual(m.billing_settings()['due'],'2027-02-02')
        self.assertEqual(submit(True,'test-csrf'),(303,'/#system'))
        self.assertEqual(m.billing_settings()['due'],'2027-02-02')
        self.assertEqual(m.RING.read_bytes(),ring)

    def test_payment_and_room_text_have_no_shadow(self):
        with patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':True}), patch.object(m,'read_stats',return_value=None):
            page=m.page('csrf')
        import re
        self.assertTrue(re.findall(r'text-shadow:([^;}]+)',page))
        self.assertTrue(all(v.strip()=='none' for v in re.findall(r'text-shadow:([^;}]+)',page)))
if __name__=='__main__': unittest.main()
