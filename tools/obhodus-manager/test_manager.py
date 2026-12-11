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
        patch.object(m,'ready',return_value=True).start()
        patch.object(m,'identity',return_value=IDENT).start()
        patch.object(m,'checkpoint',return_value=CHECK).start()
        self.owner={'id':'1'*32,'name':'Owner','key':'a'*64,'owner':True,'active':True}
        self.guest={'id':'2'*32,'name':'Guest','key':'b'*64,'owner':False,'active':True}
        m.save({'prefix':'olcrtc://mtslink?vp8channel@demo#','suffix':'','users':[self.owner,self.guest]})
        m.atomic(state/'apply.json',json.dumps({'status':'confirmed','digest':m.ring_digest(),'identity':IDENT,'result':{'count':2,'closed':0}}))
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
        m.record_pending()
        with patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()), patch.object(m,'journal_entries',return_value=[ack(2,0,0,0)]), patch.object(m,'active',return_value=True):
            m.mutate('sync','','')
        self.assertTrue(m.confirmed())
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
        self.assertIn('Копировать ссылку',page)
        self.assertIn('Подтверждена журналом',page)
        self.assertIn('nonce="test"',page)

if __name__=='__main__': unittest.main()
