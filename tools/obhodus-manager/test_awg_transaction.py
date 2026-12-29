"""Actual shell transaction (isolated temporary fake AWG). No Docker/VPS."""
import hashlib,json,os,subprocess,tempfile,unittest
from pathlib import Path
import awg_manager as a
from test_awg_manager import BASE,NEW_PUB,NEW_PSK,OTHER_PUB,OLD_PUB
CLI=r'''#!/usr/bin/env python3
import os,json,sys
from pathlib import Path
p=Path(os.environ['FAKE_LIVE']);d=json.loads(p.read_text());args=sys.argv[1:]
if args[0]=='show':
    if args[-1]=='peers': print('\n'.join(d))
    else: print('\n'.join(k+'\t'+v['ip'] for k,v in d.items()))
elif args[0]=='set':
    k=args[3]
    if args[4]=='remove': d.pop(k,None)
    else:
        if os.environ.get('FAKE_SET_FAIL')=='1':sys.exit(1)
        d[k]={'ip':args[5],'psk':'','advanced':''}
        if 'preshared-key' in args: d[k]['psk']=Path(args[args.index('preshared-key')+1]).read_text().strip()
        if 'advanced-security' in args: d[k]['advanced']=args[args.index('advanced-security')+1]
    p.write_text(json.dumps(d))
else:sys.exit(2)
'''
class TransactionTest(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name);self.dir=self.root/'awg';self.dir.mkdir()
        self.conf=self.dir/'awg0.conf';self.conf.write_text(BASE)
        self.live=self.root/'live.json'
        self.initial={k:{'ip':v[0],'psk':'persist','advanced':'old'} for k,v in a.file_peers(a.section_config(BASE)[1]).items()}
        self.live.write_text(json.dumps(self.initial))
        bindir=self.root/'bin';bindir.mkdir()
        for name,code in [('awg',CLI),('awg-quick','#!/bin/sh\ncat "$2"\n')]:
            p=bindir/name;p.write_text(code);p.chmod(0o755)
        self.env=dict(os.environ,PATH=str(bindir)+':'+os.environ['PATH'],FAKE_LIVE=str(self.live))
        self.script=a.APPLY.replace('/opt/amnezia/awg',str(self.dir))
        self.new=BASE+'\n[Peer]\nPublicKey = '+NEW_PUB+'\nPresharedKey = '+NEW_PSK+'\nAdvancedSecurity = true\nAllowedIPs = 10.8.1.3/32\n'
    def apply(self,new,action,expected=None):
        expected=expected or hashlib.sha256(self.conf.read_bytes()).hexdigest()
        return subprocess.run(['sh','-c',self.script,'sh',expected,NEW_PUB,'10.8.1.3/32',action,'true'],input=new.encode(),env=self.env,capture_output=True,timeout=10)
    def test_exact_delta_and_revoke(self):
        r=self.apply(self.new,'add');self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(self.conf.read_text(),self.new)
        d=json.loads(self.live.read_text());self.assertEqual(d[NEW_PUB],{'ip':'10.8.1.3/32','psk':NEW_PSK,'advanced':'true'})
        self.assertEqual(d[OTHER_PUB],self.initial[OTHER_PUB]);self.assertEqual(d[OLD_PUB],self.initial[OLD_PUB])
        r=self.apply(BASE,'remove');self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(self.conf.read_text(),BASE);self.assertEqual(json.loads(self.live.read_text()),self.initial)
    def test_cas_rejects_stale(self):
        r=self.apply(self.new,'add','0'*64);self.assertNotEqual(r.returncode,0)
        self.assertEqual(self.conf.read_text(),BASE);self.assertEqual(json.loads(self.live.read_text()),self.initial)
    def test_failed_add_rolls_back(self):
        self.env['FAKE_SET_FAIL']='1'
        r=self.apply(self.new,'add');self.assertNotEqual(r.returncode,0)
        self.assertEqual(self.conf.read_text(),BASE);self.assertEqual(json.loads(self.live.read_text()),self.initial)
        self.assertFalse((self.dir/'.obhodus-manager-lock').exists())
if __name__=='__main__':unittest.main()
