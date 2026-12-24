"""Isolated filesystem transaction tests, fake systemd only. Run as root on CI."""
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import deploy_reserve_stats as d

class DeploymentTransaction(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        self.home=root/'reserve'
        self.state=root/'state'
        self.units=root/'units'
        self.backup=root/'backup'
        for p in (self.home,self.state,self.units,self.backup): p.mkdir(mode=0o700)
        self.mts=root/'mts.yaml'
        self.old=Path(os.environ['AUDITED_RESERVE_WRAPPER']).read_bytes()
        self.wrapper=self.home/'reserve.py'
        self.wrapper.write_bytes(self.old)
        self.stock=self.home/'olcrtc'
        self.stock.write_bytes(b'synthetic-stock-core')
        self.key='11'*32
        self.ring=(self.state/'keys.txt')
        self.ring.write_text('# obhodus-manager/v2\n# '+json.dumps({'users':[{'key':self.key,'active':True}]})+'\n'+self.key+'\n')
        self.room=self.home/'ktalk.room'
        self.room.write_text('https://synthetic.ktalk.ru/fake\n')
        self.mts.write_text('synthetic configuration')
        scope={'__name__':'fixture'}
        exec(compile(self.old,'reserve.py','exec'),scope)
        (self.units/d.KTALK).write_bytes(scope['unit']('ktalk'))
        self.candidate=root/'candidate'
        raw=bytearray(128); raw[:6]=b'\x7fELF\x02\x01'
        struct.pack_into('<H',raw,18,62)
        self.candidate.write_bytes(bytes(raw))
        self.expected=d.sha(bytes(raw))
        for p,v in {
            'HOME':self.home, 'STATE':self.state, 'UNITS':self.units, 'BACKUP_ROOT':self.backup,
            'MTS_CONFIG':self.mts, 'STOCK':{'x86_64':d.sha(self.stock.read_bytes())},
        }.items():
            m=patch.object(d,p,v); m.start(); self.addCleanup(m.stop)
        m=patch.object(platform,'machine',return_value='x86_64');m.start();self.addCleanup(m.stop)
        m=patch.object(d,'identity',side_effect=lambda u:{d.MAIN:'1'*32,d.KTALK:'2'*32,d.DION:None}[u]);self.ident=m.start();self.addCleanup(m.stop)
        m=patch.object(d,'read_stats',return_value={'link':'up'});m.start();self.addCleanup(m.stop)
        m=patch.object(d,'health',return_value=True);self.health=m.start();self.addCleanup(m.stop)
        m=patch.object(d,'ctl',return_value=MagicMock(returncode=0));self.ctl=m.start();self.addCleanup(m.stop)
        self.baseline={p:p.read_bytes() for p in (self.stock,self.room,self.ring,self.mts)}
    def unchanged(self):
        for p,b in self.baseline.items(): self.assertEqual(p.read_bytes(),b)
        self.assertTrue(all(call.args[-1]==d.KTALK for call in self.ctl.call_args_list))
    def test_exact_transaction_and_ring(self):
        d.run(self.candidate,self.expected)
        self.unchanged()
        self.assertEqual(self.ctl.call_args_list[0].args,('restart',d.KTALK))
        self.assertEqual(self.health.call_args_list[0].args,([d.sha(bytes.fromhex(self.key))[:16]],))
        self.assertEqual((self.home/'olcrtc-ktalk-stats').read_bytes(),self.candidate.read_bytes())
        self.assertEqual((self.home/'olcrtc-ktalk-stats').stat().st_mode&0o777,0o755)
        new=self.wrapper.read_text()
        self.assertIn('if p == \'ktalk\':\n        require(digest(private(KTALK_BINARY))',new)
        self.assertIn(self.expected,new)
        self.assertIn('path = BINARY',new)
        self.assertEqual(len(list(self.backup.glob('*/reserve.py'))),1)
    def test_failed_health_rolls_back(self):
        self.health.side_effect=[False,True]
        with self.assertRaises(d.Stop): d.run(self.candidate,self.expected)
        self.unchanged()
        self.assertEqual(self.wrapper.read_bytes(),self.old)
        self.assertFalse((self.home/'olcrtc-ktalk-stats').exists())
        self.assertEqual([x.args[0] for x in self.ctl.call_args_list],['restart','stop','reset-failed','start'])
        self.assertEqual(self.health.call_args_list[-1].args,(None,))
    def test_mismatch_and_modified_wrapper_stop_before_change(self):
        with self.assertRaises(d.Stop): d.run(self.candidate,'0'*64)
        self.assertEqual(self.wrapper.read_bytes(),self.old)
        self.assertEqual(self.ctl.call_count,0)
        self.wrapper.write_bytes(self.old+b'\n# modified\n')
        with self.assertRaises(d.Stop): d.run(self.candidate,self.expected)
        self.assertEqual(self.ctl.call_count,0)
        self.assertFalse((self.home/'olcrtc-ktalk-stats').exists())
        self.unchanged()
    def test_sessions_and_ring_must_be_truthful(self):
        kid=d.sha(bytes.fromhex(self.key))[:16]
        self.assertTrue(d.valid_stats({'link':'up','sessions':{},'ring_key_ids':[kid]},[kid]))
        self.assertTrue(d.valid_stats({'link':'up','sessions':{kid:1},'ring_key_ids':[kid]},[kid]))
        for bad in (
            {'link':'up','ring_key_ids':[kid]},
            {'link':'up','sessions':{},'ring_key_ids':[]},
            {'link':'up','sessions':{'0'*16:1},'ring_key_ids':[kid]},
            {'link':'up','sessions':{kid:True},'ring_key_ids':[kid]},
            {'link':'down','sessions':{},'ring_key_ids':[kid]},
        ):
            self.assertFalse(d.valid_stats(bad,[kid]))
    def test_other_service_change_rolls_back_and_never_touches_it(self):
        self.ident.side_effect=['1'*32,None,'2'*32,'9'*32,None]
        with self.assertRaises(d.Stop): d.run(self.candidate,self.expected)
        self.unchanged()
        self.assertEqual(self.wrapper.read_bytes(),self.old)
        self.assertFalse((self.home/'olcrtc-ktalk-stats').exists())
    def test_candidate_missing_fails_no_change(self):
        self.candidate.unlink()
        with self.assertRaises(OSError): d.run(self.candidate,self.expected)
        self.assertEqual(self.ctl.call_count,0)
        self.assertEqual(self.wrapper.read_bytes(),self.old)

if __name__=='__main__': unittest.main()
