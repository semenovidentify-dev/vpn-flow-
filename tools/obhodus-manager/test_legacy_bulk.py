import contextlib, hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
import manager as m

class LegacyBulkTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.state=Path(temp.name);self.ring=self.state/'keys.txt'
        self.owner={'id':'1'*32,'name':'Original','key':'a'*64,'owner':True,'active':True}
        self.old={'id':'2'*32,'name':'Old','key':'b'*64,'owner':False,'active':True}
        self.new={'id':'3'*32,'name':'New owner','key':'c'*64,'owner':False,'active':True}
        self.guest={'id':'4'*32,'name':'New guest','key':'d'*64,'owner':False,'active':True}
        self.blocked={'id':'5'*32,'name':'Blocked old','key':'e'*64,'owner':False,'active':False}
        self.rows={self.new['id']:{'owner':True,'tested':True,'mode':'both'},self.guest['id']:{'owner':False,'tested':False,'mode':'lte'}}
        self.registry=Mock();self.registry.lock.side_effect=contextlib.nullcontext
        self.reload=Mock()
        stack=contextlib.ExitStack();self.addCleanup(stack.close)
        for obj,key,value in [(m,'STATE',self.state),(m,'RING',self.ring),(m,'ready',lambda:True),(m,'confirmed',lambda:True),(m,'paired_registry',lambda:self.registry),(m.paired_access,'records',lambda state:self.rows),(m,'checkpoint',lambda:{'fixture':True}),(m,'reload_confirm',self.reload),(m,'record_pending',lambda:None)]:
            stack.enter_context(patch.object(obj,key,value))
        m.save({'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'','users':[self.owner,self.old,self.new,self.guest,self.blocked]})
    def test_preview_and_exact_revoke(self):
        old=self.ring.read_bytes();p=m.legacy_lte_bulk();self.assertEqual(p['count'],2)
        self.assertEqual(self.ring.read_bytes(),old);self.reload.assert_not_called()
        result=m.legacy_lte_bulk(p['token']);self.assertEqual(result['count'],2)
        self.assertEqual(m.load()['users'],[self.owner,self.new,self.guest]);self.reload.assert_called_once_with({'fixture':True},3,(0,1))
        self.assertEqual((self.state/'keys.backup').read_bytes(),old)
    def test_stale_preview(self):
        p=m.legacy_lte_bulk();doc=m.load();doc['users'][1]['active']=False;m.save(doc);before=self.ring.read_bytes()
        with self.assertRaises(m.paired_access.PairError):m.legacy_lte_bulk(p['token'])
        self.assertEqual(self.ring.read_bytes(),before);self.reload.assert_not_called()
    def test_requires_attested_owner_and_live_credential(self):
        before=self.ring.read_bytes();self.rows[self.new['id']]['tested']=False
        with self.assertRaises(m.paired_access.PairError):m.legacy_lte_bulk()
        self.rows[self.new['id']]['tested']=True;self.registry.wifi.export.side_effect=ValueError()
        with self.assertRaises(m.paired_access.PairError):m.legacy_lte_bulk()
        self.assertEqual(self.ring.read_bytes(),before);self.reload.assert_not_called()
    def test_no_false_success_after_core_timeout(self):
        p=m.legacy_lte_bulk();self.reload.side_effect=ValueError()
        result=m.legacy_lte_bulk(p['token']);self.assertIn('не подтверждено',result['message'])
        self.assertEqual(m.load()['users'],[self.owner,self.new,self.guest])

if __name__=='__main__':unittest.main()
