import concurrent.futures,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import paired_access as p
import awg_manager as awg
from test_awg_manager import Fake,PROFILE,NEW_PRIV
class LTE:
    def __init__(self):self.users={};self.calls=0;self.fail=False;self.preflight_fail=False
    def preflight(self):
        if self.preflight_fail:raise p.PairError('LTE not ready')
    def has(self,uid):return uid in self.users
    def issue(self,uid,name):
        self.calls+=1
        if self.fail:raise ValueError('LTE acknowledgement unknown')
        self.users.setdefault(uid,name)
    def export(self,uid):
        if uid not in self.users:raise ValueError('not active')
        return 'fixture-lte-key'
    authoritative_export=export
    live_export=export
class PairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.state=Path(self.tmp.name)
        self.fake=Fake();self.wifi=awg.Manager(self.state,self.fake);self.lte=LTE();self.reg=p.Registry(self.state,self.lte,self.wifi)
    def test_unified_live_nonmutating(self):
        import base64
        self.wifi.template(PROFILE)
        self.lte.live_export=self.lte.export
        for mode in ('both','lte','wifi'):
            if mode=='wifi':
                self.fake.new_private=__import__('test_awg_manager').key(73)
                self.fake.new_public=__import__('test_awg_manager').key(74)
            uid=self.reg.issue({'both':'a','lte':'b','wifi':'c'}[mode]*32,'Test '+mode,mode,False)['id']
            before=(self.lte.calls,len(self.fake.writes))
            link=self.reg.unified(uid)
            self.assertTrue(link.startswith('obhodus://import/v1/'))
            self.assertTrue(self.reg.unified(uid)==link)
            obj=json.loads(base64.urlsafe_b64decode(link.split('/')[-1]+'==='))
            self.assertEqual(list(obj),['v',*p.MODES[mode]])
            self.assertEqual(obj['v'],1)
            self.assertEqual(before,(self.lte.calls,len(self.fake.writes)))
            if 'lte' in obj:
                del self.lte.users[uid]
                with self.assertRaises(p.PairError):self.reg.unified(uid)
    def test_pending_never_exported(self):
        self.wifi.template(PROFILE)
        self.fake.fail=True
        uid=self.reg.issue('b'*32,'Test','both',False)['id']
        with self.assertRaises(p.PairError):self.reg.unified(uid)
    def test_preflight_both_before_side_effect(self):
        with self.assertRaises(awg.AwgError):self.reg.issue('a'*32,'Pixel','both',False)
        self.assertEqual(self.lte.calls,0);self.assertEqual(p.records(self.state),{})
        self.wifi.template(PROFILE);self.lte.preflight_fail=True
        with self.assertRaises(p.PairError):self.reg.issue('a'*32,'Pixel','both',False)
        self.assertFalse(self.fake.writes)
    def test_partial_awg_failure_retry_same_key_and_id(self):
        self.wifi.template(PROFILE);self.fake.fail=True
        r=self.reg.issue('b'*32,'Pixel','both',False);uid=r['id'];self.assertNotEqual(uid,'b'*32)
        self.assertEqual((r['lte'],r['wifi']),('ready','pending'));self.assertEqual(self.lte.calls,1)
        raw=(self.state/'awg-manager'/'clients.json').read_text();self.assertIn(NEW_PRIV,raw)
        self.assertNotIn(NEW_PRIV,(self.state/'paired-users.json').read_text())
        self.fake.fail=False;restarted=p.Registry(self.state,self.lte,awg.Manager(self.state,self.fake))
        r=restarted.retry(uid);self.assertEqual((r['lte'],r['wifi']),('ready','ready'));self.assertEqual(self.lte.calls,1)
        self.assertIn(NEW_PRIV,self.wifi.export(uid));self.assertEqual(len(self.fake.writes),2)
        self.assertEqual(restarted.issue('b'*32,'Pixel','both',False)['id'],uid);self.assertEqual(len(self.fake.writes),2)
    def test_partial_lte_failure_preserves_wifi(self):
        self.wifi.template(PROFILE);self.lte.fail=True
        r=self.reg.issue('c'*32,'Pixel','both',False);uid=r['id'];self.assertEqual((r['lte'],r['wifi']),('pending','ready'))
        self.lte.fail=False;self.assertEqual(self.reg.retry(uid)['lte'],'ready');self.assertEqual(len(self.fake.writes),1)
    def test_concurrent_same_request_one_pair_one_peer(self):
        self.wifi.template(PROFILE)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:out=list(pool.map(lambda _:self.reg.issue('d'*32,'Pixel','both',False),range(4)))
        self.assertEqual(len({r['id'] for r in out}),1);self.assertEqual(len(self.fake.writes),1);self.assertEqual(self.lte.calls,1)
        with self.assertRaises(p.PairError):self.reg.issue('d'*32,'Different','both',False)
    def test_same_name_never_matches_legacy_or_other_pair(self):
        self.lte.users['1'*32]='Pixel';a=self.reg.issue('e'*32,'Pixel','lte',False);b=self.reg.issue('f'*32,'Pixel','lte',False)
        self.assertNotEqual(a['id'],b['id']);self.assertIn('1'*32,self.lte.users);self.assertEqual(len(self.lte.users),3)
    def test_owner_attestation_and_last_access_guard(self):
        self.wifi.template(PROFILE);r=self.reg.issue('1'*32,'Mine','both',True);uid=r['id']
        self.assertTrue(p.protected(self.state,uid));self.assertFalse(self.reg.migration_allowed())
        with self.assertRaises(p.PairError):self.reg.issue('2'*32,'Second owner','both',True)
        self.reg.attest(uid);self.assertTrue(self.reg.migration_allowed())
        self.lte.users.pop(uid);self.assertFalse(self.reg.migration_allowed())
    def test_ready_revoked_side_never_recreated_on_retry(self):
        self.wifi.template(PROFILE);r=self.reg.issue('3'*32,'Pixel','both',False);uid=r['id'];self.wifi.revoke(uid)
        self.reg.retry(uid);self.assertFalse(self.wifi.has_client(uid));self.assertEqual(len(self.fake.writes),2)
    def test_crash_after_side_write_before_update(self):
        self.wifi.template(PROFILE);original=self.reg.save;calls=0
        def fail_save(doc):
            nonlocal calls;calls+=1
            if calls==2:raise OSError('crash after LTE commit')
            original(doc)
        with patch.object(self.reg,'save',side_effect=fail_save):r=self.reg.issue('4'*32,'Pixel','both',False)
        uid=r['id'];self.assertEqual(len(self.lte.users),1);self.assertEqual(len(self.fake.writes),1)
        resumed=p.Registry(self.state,self.lte,awg.Manager(self.state,self.fake));r=resumed.retry(uid)
        self.assertEqual((r['lte'],r['wifi']),('ready','ready'));self.assertEqual(len(self.lte.users),1);self.assertEqual(len(self.fake.writes),1)
if __name__=='__main__':unittest.main()
