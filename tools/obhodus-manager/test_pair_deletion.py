import tempfile,unittest
from pathlib import Path
import paired_access as p
import awg_manager as awg
from test_awg_manager import Fake,PROFILE

class LTE:
    def __init__(self):self.users={};self.calls=0;self.reserve='unverified';self.fail=False;self.protected=set()
    def preflight(self):pass
    def has(self,uid):return uid in self.users
    def issue(self,uid,name):self.calls+=1;self.users[uid]=name
    def retirement_guard(self,uid):
        if uid in self.protected:raise ValueError('owner protected')
    def retire(self,uid,check_only=False,retry=False):
        self.retirement_guard(uid)
        if self.fail:raise ValueError('ambiguous')
        if check_only and uid in self.users:raise ValueError('still present')
        if not check_only:self.users.pop(uid,None)
        return self.reserve
    def authoritative_export(self,uid):
        if uid not in self.users:raise ValueError('not active')
        return 'fixture-lte-key'
    live_export=authoritative_export

class DeletionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.state=Path(tmp.name)
        self.fake=Fake();self.wifi=awg.Manager(self.state,self.fake);self.wifi.template(PROFILE);self.lte=LTE()
        self.reg=p.Registry(self.state,self.lte,self.wifi)
    def create(self,owner=False,mode='both'):
        return self.reg.issue('1'*32,'Test',mode,owner)['id']
    def test_existing_orphan_hidden_only_after_explicit_delete_and_tombstone_retained(self):
        uid=self.create();self.lte.users.pop(uid);self.wifi.revoke(uid)
        self.assertEqual(len(self.reg.status()),1);self.assertEqual(p.deletions(self.state),{})
        writes=len(self.fake.writes);calls=self.lte.calls
        r=self.reg.delete(uid);self.assertTrue(r['archived']);self.assertEqual(r['reserve'],'unverified')
        self.assertEqual(self.reg.status(),[]);self.assertEqual(self.reg.archived()[0]['id'],uid)
        self.assertIn(uid,p.records(self.state));self.assertIn(uid,p.deletions(self.state))
        self.assertEqual((len(self.fake.writes),self.lte.calls),(writes,calls))
        with self.assertRaises(p.PairError):self.reg.retry(uid)
        with self.assertRaises(p.PairError):self.reg.issue('1'*32,'Test','both',False)
        with self.assertRaises(p.PairError):self.reg.unified(uid)
    def test_partial_wifi_revoke_failure_is_retryable_never_reissues(self):
        uid=self.create();self.fake.fail=True
        r=self.reg.delete(uid);self.assertFalse(r['archived']);self.assertEqual((r['lte'],r['wifi']),('absent','pending'))
        self.assertNotIn(uid,self.lte.users);self.assertTrue(self.wifi.has_client(uid))
        self.assertEqual(self.reg.status()[0]['deletion']['phase'],'pending')
        with self.assertRaises(p.PairError):self.reg.retry(uid)
        self.fake.fail=False;self.reg=p.Registry(self.state,self.lte,self.wifi)
        r=self.reg.delete(uid);self.assertTrue(r['archived']);self.assertFalse(self.wifi.has_client(uid));self.assertEqual(self.lte.calls,1)
    def test_known_reserve_mismatch_visible_then_archive_unknown_and_verify(self):
        uid=self.create(mode='lte');self.lte.reserve='mismatch'
        r=self.reg.delete(uid);self.assertFalse(r['archived']);self.assertEqual(r['reserve'],'mismatch')
        self.assertEqual(len(self.reg.status()),1);self.assertNotIn(uid,self.lte.users)
        self.lte.reserve='unverified';self.assertTrue(self.reg.delete(uid)['archived'])
        self.lte.reserve='confirmed';r=self.reg.verify_deletion(uid);self.assertTrue(r['archived']);self.assertEqual(r['reserve'],'confirmed')
        self.assertEqual(self.lte.calls,1);self.assertIn(uid,p.deletions(self.state))
    def test_owner_never_mutated(self):
        uid=self.create(owner=True);writes=len(self.fake.writes)
        with self.assertRaises(p.PairError):self.reg.delete(uid)
        self.assertIn(uid,self.lte.users);self.assertTrue(self.wifi.has_client(uid));self.assertEqual(len(self.fake.writes),writes);self.assertFalse(p.deletions(self.state))
    def test_source_guard_prevents_partial_lte_deletion(self):
        uid=self.create()
        with self.wifi.lock() as path:
            doc=self.wifi.load(path);doc['template']['source_public']=doc['clients'][uid]['public'];self.wifi.save(path,doc)
        writes=len(self.fake.writes)
        with self.assertRaises(awg.AwgError):self.reg.delete(uid)
        self.assertIn(uid,self.lte.users);self.assertTrue(self.wifi.has_client(uid));self.assertEqual(len(self.fake.writes),writes);self.assertFalse(p.deletions(self.state))
    def test_archive_verification_never_deletes_reappearing_key(self):
        uid=self.create(mode='lte');self.assertTrue(self.reg.delete(uid)['archived'])
        self.lte.users[uid]='restored'
        r=self.reg.verify_deletion(uid);self.assertFalse(r['archived'])
        self.assertIn(uid,self.lte.users);self.assertEqual(self.reg.status()[0]['deletion']['phase'],'pending')
        self.assertTrue(self.reg.delete(uid)['archived']);self.assertNotIn(uid,self.lte.users)
if __name__=='__main__':unittest.main()
