import tempfile,unittest
from pathlib import Path
import paired_access as p
import awg_manager as awg
from test_awg_manager import Fake,PROFILE

class LTE:
    def __init__(self):self.users={};self.calls=0;self.reserve='confirmed';self.fail=False;self.protected=set()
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
        r=self.reg.delete(uid);self.assertTrue(r['archived']);self.assertEqual(r['reserve'],'confirmed')
        self.assertEqual(self.reg.status(),[]);self.assertEqual(self.reg.archived(),[])
        self.assertNotIn(uid,p.records(self.state));self.assertIn(uid,p.deletions(self.state))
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
    def test_mismatch_and_timeout_pending_until_inventory_verified(self):
        uid=self.create(mode='lte');self.lte.reserve='mismatch'
        r=self.reg.delete(uid);self.assertFalse(r['archived']);self.assertEqual(r['reserve'],'mismatch')
        self.assertEqual(len(self.reg.status()),1);self.assertNotIn(uid,self.lte.users)
        self.lte.reserve='unverified';self.assertFalse(self.reg.delete(uid)['archived'])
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
        uid=self.create(mode='lte')
        self.reg._save_deletions({uid:{'phase':'archived','lte':'absent','wifi':'not_requested','reserve':'confirmed'}})
        self.lte.users[uid]='restored'
        r=self.reg.verify_deletion(uid);self.assertFalse(r['archived'])
        self.assertIn(uid,self.lte.users);self.assertEqual(self.reg.status()[0]['deletion']['phase'],'pending')
        self.assertTrue(self.reg.delete(uid)['archived']);self.assertNotIn(uid,self.lte.users)
    def test_v32_migration_is_read_only_until_retry(self):
        uid=self.create()
        self.lte.users.pop(uid);self.wifi.revoke(uid)
        self.reg._save_deletions({uid:{'phase':'archived','lte':'absent','wifi':'absent','reserve':'unverified'}})
        (self.state/'paired-receipts.json').unlink()
        prev=(self.state/'paired-deletions.json').read_bytes()
        reg=p.Registry(self.state,self.lte,awg.Manager(self.state,self.fake))
        self.assertEqual(reg.status()[0]['deletion']['phase'],'pending')
        self.assertEqual(prev,(self.state/'paired-deletions.json').read_bytes())
        self.assertEqual(reg.archived(),[])
        with self.assertRaises(p.PairError):reg.unified(uid)
        n=len(self.fake.writes)
        self.assertTrue(reg.delete(uid)['ok'])
        self.assertEqual(len(self.fake.writes),n)
        self.assertNotIn(uid,p.records(self.state))
        self.assertNotIn('Test',(self.state/'paired-receipts.json').read_text())

    def test_duplicate_deletion_double_submit_and_new_user_same_name(self):
        import concurrent.futures
        from test_awg_manager import key
        uid=self.create()
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            result=list(pool.map(lambda _:self.reg.delete(uid),range(5)))
        self.assertTrue(all(x['ok'] for x in result))
        self.assertEqual(len(self.fake.writes),2)
        self.fake.new_private=key(32);self.fake.new_public=key(33)
        other=self.reg.issue('2'*32,'Test','both',False)['id']
        self.assertNotEqual(uid,other)
        self.assertTrue(self.reg.delete(uid)['ok'])
        self.assertIn(other,self.lte.users);self.assertTrue(self.wifi.has_client(other))
        with self.assertRaises(p.PairError):self.reg.issue('1'*32,'Test','both',False)

    def test_lost_awg_record_cannot_be_mistaken_for_revocation(self):
        uid=self.create()
        with self.wifi.lock() as path:
            doc=self.wifi.load(path);v=doc['clients'].pop(uid);self.wifi.save(path,doc)
        self.assertIn(v['public'],self.fake.live)
        self.assertFalse(self.reg.delete(uid)['ok'])
        self.assertEqual(p.deletions(self.state)[uid]['wifi'],'pending')
        self.assertIn(v['public'],self.fake.live)
        with self.wifi.lock() as path:
            doc['clients'][uid]=v;self.wifi.save(path,doc)
        self.assertTrue(self.reg.delete(uid)['ok'])

    def test_changed_peer_never_targeted(self):
        from test_awg_manager import key
        uid=self.create()
        with self.wifi.lock() as path:
            doc=self.wifi.load(path);doc['clients'][uid]['public']=key(31);self.wifi.save(path,doc)
        with self.assertRaises(p.PairError):self.reg.delete(uid)
        self.assertIn(uid,self.lte.users)
        self.assertEqual(len(self.fake.writes),1)

    def test_unavailable_lte_cannot_block_wifi_retirement(self):
        uid=self.create();self.lte.fail=True
        res=self.reg.delete(uid)
        self.assertFalse(res['archived']);self.assertEqual(res['wifi'],'absent')
        self.assertFalse(self.wifi.has_client(uid))
        self.lte.fail=False
        self.assertTrue(self.reg.delete(uid)['ok'])
        self.assertEqual(len(self.fake.writes),2)

    def test_crash_after_awg_removal_before_registry_write(self):
        from unittest.mock import patch
        uid=self.create()
        with patch.object(self.wifi,'save',side_effect=OSError()):
            self.assertFalse(self.reg.delete(uid)['ok'])
        n=len(self.fake.writes)
        reg=p.Registry(self.state,self.lte,awg.Manager(self.state,self.fake))
        self.assertTrue(reg.delete(uid)['archived'])
        self.assertEqual(len(self.fake.writes),n)
        self.assertNotIn(uid,p.records(self.state))

    def test_lost_response_after_archive_before_cleanup_recoverable(self):
        from unittest.mock import patch
        uid=self.create()
        with patch.object(self.reg,'save',side_effect=OSError()):
            with self.assertRaises(OSError):self.reg.delete(uid)
        self.assertIn(uid,p.records(self.state))
        self.assertEqual(self.reg.archived()[0]['id'],uid)
        self.assertTrue(self.reg.verify_deletion(uid)['ok'])
        self.assertNotIn(uid,p.records(self.state))

    def test_conflicting_wifi_id_stops_old_endpoints_and_combined_export(self):
        from test_awg_manager import key
        uid=self.create()
        with self.wifi.lock() as path:
            doc=self.wifi.load(path)
            doc['clients'][uid]['public']=key(31);self.wifi.save(path,doc)
        with self.assertRaises(p.PairError):self.reg.unified(uid)
        self.assertTrue(self.reg.unified(uid,'lte').startswith('obhodus://import/'))
        state=self.wifi.probe(bindings=p.receipts(self.state))
        self.assertEqual(state['rows'][0]['status'],'conflict')
        tracked=p.receipts(self.state)[uid]['wifi']
        self.assertFalse(next(r for r in state['prior'] if r['id']==tracked)['can_revoke'])

    def test_unavailable_lte_file_after_issuance_preserves_retry(self):
        from unittest.mock import patch
        uid=self.create()
        with patch.object(self.lte,'retirement_guard',side_effect=FileNotFoundError()):
            r=self.reg.delete(uid)
        self.assertFalse(r['ok']);self.assertEqual((r['lte'],r['wifi']),('pending','absent'))
        self.assertTrue(self.reg.delete(uid)['ok'])
        self.assertEqual(len(self.fake.writes),2)

    def test_old_awg_no_companion_enrolled_before_revoke(self):
        uid='7'*32
        self.wifi.create('Old',uid)
        self.fake.fail=True
        self.assertFalse(self.reg.delete(uid,legacy_side='wifi')['ok'])
        self.assertIn(uid,p.records(self.state))
        self.assertTrue(self.wifi.has_client(uid))
        self.fake.fail=False
        self.assertTrue(self.reg.delete(uid)['ok'])
        self.assertNotIn(uid,p.records(self.state))
        self.assertEqual(self.lte.calls,0)

    def test_corrupt_record_and_symlink_are_never_followed(self):
        uid=self.create()
        path=self.state/'paired-users.json'
        path.rename(self.state/'saved')
        path.symlink_to(self.state/'saved')
        with self.assertRaises(OSError):self.reg.delete(uid)
        path.unlink();path.write_text('{}');path.chmod(0o644)
        with self.assertRaises(p.PairError):self.reg.delete(uid)
        self.assertTrue(self.lte.has(uid));self.assertTrue(self.wifi.has_client(uid))
        self.assertEqual(len(self.fake.writes),1)

    def test_replay_never_accepts_or_deletes_reappearing_id(self):
        uid=self.create(mode='lte')
        self.assertTrue(self.reg.delete(uid)['ok'])
        self.lte.users[uid]='unrelated'
        with self.assertRaises(p.PairError):self.reg.delete(uid)
        self.assertEqual(self.lte.users[uid],'unrelated')
if __name__=='__main__':unittest.main()
