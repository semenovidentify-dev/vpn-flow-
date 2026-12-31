import base64,contextlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import manager as m
import paired_access as p

class LTESyncTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.state=Path(tmp.name);self.ring=self.state/'keys.txt';room=self.state/'ktalk.room'
        room.write_text('https://fixture.ktalk.ru/test-room');room.chmod(0o600)
        self.owner={'id':'1'*32,'name':'Original','key':'a'*64,'owner':True,'active':True}
        self.uid='2'*32
        self.new={'id':self.uid,'name':'New owner','key':'b'*64,'owner':False,'active':True}
        self.ident={'pid':'123','invocation':'c'*32}
        self.stats={'link':'up','keys':{},'total':{'up':0,'down':0}}
        self.wifi=Mock();self.wifi.export.return_value='fixture-wifi-profile'
        self.signal=Mock(return_value=type('R',(),{'returncode':0})())
        self.ack=Mock(return_value=[{'_PID':'123','_SYSTEMD_INVOCATION_ID':'c'*32,'MESSAGE':'key ring reloaded: 2 keys (added 0, removed 0), closed 0 peers'}])
        stack=contextlib.ExitStack();self.addCleanup(stack.close)
        for obj,key,value in [(m,'STATE',self.state),(m,'RING',self.ring),(m,'KTALK_ROOM',room),(m,'ready',lambda:True),(m,'identity',lambda:self.ident),(m,'active',lambda service:True),(m,'cmd',self.signal),(m,'checkpoint',lambda:{**self.ident,'cursor':'test'}),(m,'journal_entries',self.ack),(m,'read_stats_raw',lambda url:self.stats),(m.awg_manager,'Manager',lambda state:self.wifi)]:
            stack.enter_context(patch.object(obj,key,value))
        m.save({'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'','users':[self.owner,self.new]})
        reg=m.paired_registry()
        reg.save({self.uid:{'request':'3'*32,'name':'New owner','mode':'both','owner':True,'tested':False,'lte':'ready','wifi':'ready'}})
        m.atomic(self.state/'apply.json',json.dumps({'status':'confirmed','digest':m.ring_digest(),'identity':self.ident,'result':{'count':2}}))
    def inventory(self):
        self.stats['ring_key_ids']=[m.key_id(self.owner['key']),m.key_id(self.new['key'])]
    def test_no_inventory_allows_existing_mts_and_wifi_but_not_strict_retirement(self):
        before=self.ring.read_bytes();self.assertIsNone(m.reserve_snapshot()['sync'])
        uri=m.paired_registry().unified(self.uid)
        raw=json.loads(base64.urlsafe_b64decode(uri.split('/')[-1]+'==='))
        self.assertEqual(set(raw),{'v','lte','wifi'});self.assertEqual(raw['wifi'],'fixture-wifi-profile')
        self.assertTrue(raw['lte'].startswith('olcrtc-bundle://v1?'))
        with self.assertRaisesRegex(p.PairError,'список ключей'):m.paired_registry().attest(self.uid)
        with self.assertRaisesRegex(p.PairError,'список ключей'):m.sync_paired_lte(self.uid,0)
        self.assertFalse(p.records(self.state)[self.uid]['tested'])
        uri=m.paired_registry().unified(self.uid,'wifi')
        raw=base64.urlsafe_b64decode(uri.split('/')[-1]+'===')
        self.assertEqual(json.loads(raw),{'v':1,'wifi':'fixture-wifi-profile'})
        self.assertEqual(self.ring.read_bytes(),before);self.signal.assert_not_called()
    def test_wifi_failure_still_blocks_combined_export(self):
        self.wifi.export.side_effect=ValueError('not active')
        with self.assertRaisesRegex(p.PairError,'Wi-Fi не подтверждён'):m.paired_registry().unified(self.uid)
        self.assertTrue(m.paired_registry().lte_export(self.uid).startswith('olcrtc-bundle://v1?'))
        self.signal.assert_not_called()
    def test_real_mts_ack_and_matching_reserve_inventory_enable_export(self):
        before=self.ring.read_bytes();m.record_pending();self.inventory()
        with self.assertRaisesRegex(p.PairError,'МТС Линк'):m.paired_registry().unified(self.uid)
        result=m.sync_paired_lte(self.uid,0)
        self.assertTrue(result['ok']);self.assertTrue(m.confirmed());self.assertIs(m.reserve_snapshot()['sync'],True)
        self.signal.assert_called_once_with('systemctl','kill','--kill-whom=main','--signal=HUP',m.SERVICE)
        self.ack.assert_called_once()
        raw=base64.urlsafe_b64decode(m.paired_registry().unified(self.uid).split('/')[-1]+'===')
        self.assertEqual(set(json.loads(raw)),{'v','lte','wifi'})
        self.assertEqual(self.ring.read_bytes(),before)
    def test_traffic_counter_mismatch_does_not_discard_exact_key_inventory(self):
        self.inventory();self.stats['total']['up']=1
        self.assertIsNone(m.reserve_snapshot()['stats'])
        self.assertIs(m.reserve_snapshot()['sync'],True)
        self.assertEqual(m.reserve_proof_code(m.reserve_snapshot()),'CONFIRMED')
        self.assertTrue(m.paired_registry().unified(self.uid).startswith('obhodus://import/v1/'))
        self.stats['ring_key_ids']=[m.key_id(self.owner['key'])]
        self.assertTrue(m.paired_registry().unified(self.uid).startswith('obhodus://import/v1/'))
        with self.assertRaises(p.PairError):m.paired_registry().attest(self.uid)
    def test_mismatch_and_old_core_no_restart(self):
        self.stats['ring_key_ids']=[m.key_id(self.owner['key'])]
        before=self.ring.read_bytes()
        with self.assertRaisesRegex(p.PairError,'не подтвердил'):m.sync_paired_lte(self.uid,0)
        exported=m.paired_registry().unified(self.uid)
        self.assertIn('lte',json.loads(base64.urlsafe_b64decode(exported.split('/')[-1]+'===')))
        with self.assertRaises(p.PairError):m.paired_registry().attest(self.uid)
        self.assertEqual(self.ring.read_bytes(),before);self.signal.assert_not_called()
    def test_nonexistent_or_blocked_key_no_signal(self):
        with self.assertRaises(p.PairError):m.sync_paired_lte('4'*32,0)
        doc=m.load();doc['users'][1]['active']=False;m.save(doc)
        with self.assertRaisesRegex(p.PairError,'заблокирован'):m.sync_paired_lte(self.uid,0)
        with self.assertRaises(p.PairError):m.paired_registry().unified(self.uid)
        self.signal.assert_not_called()
    def test_diagnostics_no_credentials(self):
        d=m.lte_diagnostics()
        self.assertEqual(d['MTS'],'CONFIRMED');self.assertEqual(d['KTALK'],'RING_INVENTORY_UNAVAILABLE')
        self.assertEqual(set(d),{'MTS','KTALK','KNOWN_STOCK_WRAPPER_AND_BINARY'})
        self.assertNotIn(self.new['key'],json.dumps(d))
    def test_legacy_mts_deletion_partial_and_exact_retry(self):
        reg=m.paired_registry()
        reg.save({})
        self.wifi.has_client.return_value=False
        self.ack.return_value[0]['MESSAGE']='key ring reloaded: 1 keys (added 0, removed 1), closed 1 peers'
        with self.assertRaises(p.PairError):reg.delete(self.owner['id'],legacy_side='lte')
        out=reg.delete(self.uid,legacy_side='lte')
        self.assertFalse(out['ok']);self.assertEqual(out['reserve'],'unverified')
        self.assertEqual(m.load()['users'],[self.owner])
        self.assertEqual((self.state/'keys.backup').read_bytes(),self.ring.read_bytes())
        self.stats['ring_key_ids']=[m.key_id(self.owner['key'])]
        self.assertTrue(reg.delete(self.uid)['ok'])
        self.assertEqual(self.signal.call_count,1)
        self.assertEqual(p.records(self.state),{})

    def test_changed_lte_id_denied_before_export_and_block(self):
        reg=m.paired_registry()
        reg._store_receipts({self.uid:{'lte':p.digest('c'*64)}})
        with self.assertRaises(p.PairError):reg.unified(self.uid)
        with self.assertRaises(p.PairError):
            with m.paired_side_guard(self.uid):m.mutate('block',self.uid,'')
        self.assertTrue(reg.unified(self.uid,'wifi'))
        self.signal.assert_not_called()
        self.assertEqual(m.load()['users'],[self.owner,self.new])

    def test_ambiguous_mts_hup_retry_reconfirms_without_deleting_twice(self):
        reg=m.paired_registry()
        row=p.records(self.state)[self.uid]
        row.update(owner=False,mode='lte',wifi='not_requested')
        reg.save({self.uid:row})
        self.signal.return_value=type('R',(),{'returncode':1})()
        self.assertFalse(reg.delete(self.uid)['ok'])
        self.assertFalse(m.confirmed());self.assertEqual(m.load()['users'],[self.owner])
        self.signal.return_value=type('R',(),{'returncode':0})()
        self.ack.return_value[0]['MESSAGE']='key ring reloaded: 1 keys (added 0, removed 1), closed 1 peers'
        self.stats['ring_key_ids']=[m.key_id(self.owner['key'])]
        self.assertTrue(m.paired_registry().delete(self.uid)['ok'])
        self.assertEqual(m.load()['users'],[self.owner])
        self.assertEqual(self.signal.call_count,2)
        for args,_ in self.signal.call_args_list:self.assertIn('--signal=HUP',args)

    def test_retry_cannot_apply_someone_elses_unconfirmed_changes(self):
        reg=m.paired_registry()
        row=p.records(self.state)[self.uid]
        row.update(owner=False,mode='lte',wifi='not_requested')
        reg.save({self.uid:row})
        self.signal.return_value=type('R',(),{'returncode':1})()
        self.assertFalse(reg.delete(self.uid)['ok'])
        doc=m.load()
        doc['users'].append(dict(self.new,id='7'*32,key='d'*64))
        m.save(doc)
        saved=self.ring.read_bytes()
        self.assertFalse(reg.delete(self.uid)['ok'])
        self.assertEqual(self.ring.read_bytes(),saved)
        self.assertEqual(self.signal.call_count,1)
if __name__=='__main__':unittest.main()
