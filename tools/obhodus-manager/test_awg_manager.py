import base64, hashlib, io, json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
import awg_manager as a
def key(i): return base64.b64encode(bytes([i])*32).decode()
SERVER_PRIV=key(1); SERVER_PUB=key(2); OLD_PRIV=key(3); OLD_PUB=key(4); OLD_PSK=key(5); OTHER_PUB=key(6); NEW_PRIV=key(7); NEW_PUB=key(8); NEW_PSK=key(9)
BASE=f"""[Interface]
Address = 10.8.1.1/24
ListenPort = 51820
PrivateKey = {SERVER_PRIV}
Jc = 4
H1 = 1-10
HeaderProtectionKey = {key(10)}
ContentPaddingAddition = 3-9
[Peer]
PublicKey = {OTHER_PUB}
AllowedIPs = 10.8.1.4/32
[Peer]
PublicKey = {OLD_PUB}
PresharedKey = {OLD_PSK}
AdvancedSecurity = true
AllowedIPs = 10.8.1.2/32
"""
PROFILE=f"""[Interface]
PrivateKey = {OLD_PRIV}
Address = 10.8.1.2/32
DNS = 1.1.1.1
MTU = 1280
Jc = 4
H1 = 1-10
HeaderProtectionKey = {key(10)}
ContentPaddingAddition = 3-9
RandomTrailers = true
MaxHandshakeAttempts = 2-4
[Peer]
PublicKey = {SERVER_PUB}
PresharedKey = {OLD_PSK}
AdvancedSecurity = true
Endpoint = example.invalid:51820
AllowedIPs = 0.0.0.0/0
PersistentKeepalive = 20-30
"""
class Fake:
    def __init__(self):
        self.raw=BASE; self.live=a.file_peers(a.section_config(BASE)[1]);self.writes=[];self.locked=False;self.fail=False;self.transfer_fail=False;self.new_private=NEW_PRIV;self.new_public=NEW_PUB
    def __call__(self,*args,data=None):
        if args==('cat',a.CONFIG): return self.raw
        if args==('awg','show',a.IFACE,'allowed-ips'): return '\n'.join(k+'\t'+' '.join(v) for k,v in self.live.items())
        if args==('awg','show',a.IFACE,'public-key'): return SERVER_PUB+'\n'
        if args==('awg','show',a.IFACE,'listen-port'): return '51820\n'
        if args==('awg','show',a.IFACE,'transfer'):
            if self.transfer_fail: raise a.AwgError('transfer unavailable')
            return '\n'.join(k+'\t1024\t2048' for k in self.live)
        if args==('awg','show',a.IFACE,'latest-handshakes'): return OLD_PUB+'\t'+str(int(time.time()))+'\n'
        if args==('awg','--version'): return 'amneziawg-tools v3.1.20260812 - https://amnezia.org\n'
        if args==('awg','pubkey'): return {SERVER_PRIV:SERVER_PUB,OLD_PRIV:OLD_PUB,NEW_PRIV:NEW_PUB,self.new_private:self.new_public}[data.strip()]+'\n'
        if args==('awg','genkey'): return self.new_private+'\n'
        if args==('awg','genpsk'): return NEW_PSK+'\n'
        if args[0]=='test':
            if self.locked: raise a.AwgError('locked')
            return ''
        if args[:2]==('sh','-c'):
            self.writes.append(args)
            assert args[4]==hashlib.sha256(self.raw.encode()).hexdigest()
            if self.fail: raise a.AwgError('failed transaction')
            before=dict(self.live); after=a.file_peers(a.section_config(data)[1])
            target=args[5]
            assert {k:v for k,v in before.items() if k!=target}=={k:v for k,v in after.items() if k!=target}
            self.raw=data;self.live=after;return ''
        raise AssertionError(args)
class TestManager(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name);self.fake=Fake();self.m=a.Manager(self.path,self.fake)
    def seed(self):
        return {'server':SERVER_PUB,'source_public':OLD_PUB,'address':'10.8.1.2/32','psk_sha256':hashlib.sha256(OLD_PSK.encode()).hexdigest(),'hpk_sha256':hashlib.sha256(key(10).encode()).hexdigest(),'options':{'dns':'1.1.1.1','jc':'4','h1':'1-10','randomtrailers':'on','disablecookies':'on','rekeyaftertime':'100-200','rekeytimeout':'1-2','rejectaftertime':'120-220','keepalivetimeout':'10-20','maxhandshakeattempts':'2-4'},'endpoint':'example.invalid:51820','allowedips':'0.0.0.0/0, ::/0','keepalive':'20-30','client_advanced':'true'}
    def test_seed_exact_live_source_no_peer_mutation(self):
        before=self.fake.raw;seed=self.seed();self.assertTrue(self.m.seed_template(seed));self.assertFalse(self.m.seed_template(seed))
        self.assertEqual(self.fake.raw,before);self.assertEqual(self.fake.writes,[])
        data=(self.path/'awg-manager'/'clients.json').read_text()
        self.assertNotIn(OLD_PRIV,data);self.assertNotIn(OLD_PSK,data);self.assertNotIn(SERVER_PRIV,data)
        self.assertEqual((self.path/'awg-manager'/'clients.json').stat().st_mode&0o777,0o600)
        cfg=self.m.create('Pixel','a'*32);self.assertIn('PersistentKeepalive = 20-30',cfg);self.assertIn('AllowedIPs = 0.0.0.0/0, ::/0',cfg);self.assertIn('HeaderProtectionKey = '+key(10),cfg);self.assertIn('RandomTrailers = on',cfg)
    def test_seed_mismatch_no_state_or_peer_change(self):
        for k,v in [('server',OTHER_PUB),('source_public',NEW_PUB),('address','10.8.1.3/32'),('psk_sha256','0'*64),('hpk_sha256','0'*64),('options',{'privatekey':OLD_PRIV}),('options',{'dns':'1.1.1.1\nPrivateKey = '+OLD_PRIV})]:
            seed=self.seed();seed[k]=v
            with self.assertRaises(a.AwgError):self.m.seed_template(seed)
            self.assertFalse((self.path/'awg-manager'/'clients.json').exists())
            self.assertEqual(self.fake.writes,[])
    def test_seed_cannot_replace_existing_template(self):
        self.m.template(PROFILE);file=self.path/'awg-manager'/'clients.json';before=file.read_bytes()
        with self.assertRaises(a.AwgError):self.m.seed_template(self.seed())
        self.assertEqual(file.read_bytes(),before);self.assertEqual(self.fake.writes,[])
    def test_create_revoke_preserves_old_peers(self):
        self.m.template(PROFILE);config=self.m.create('Pixel 10','a'*32)
        self.assertIn('Address = 10.8.1.3/32',config);self.assertIn('DNS = 1.1.1.1',config);self.assertIn('HeaderProtectionKey = ',config);self.assertIn('ContentPaddingAddition = 3-9',config);self.assertIn('AdvancedSecurity = true',config)
        self.assertNotIn(OLD_PRIV,config);self.assertNotIn(OLD_PSK,config)
        self.assertEqual(self.fake.live[NEW_PUB],('10.8.1.3/32',));self.assertEqual(self.m.export('a'*32),config)
        self.assertEqual(self.m.create('Pixel 10','a'*32),config);self.assertEqual(len(self.fake.writes),1)
        self.m.revoke('a'*32);self.assertEqual(self.fake.live,a.file_peers(a.section_config(BASE)[1]))
        self.assertNotIn(NEW_PUB,self.fake.raw);self.assertIn(OTHER_PUB,self.fake.raw);self.assertIn(OLD_PSK,self.fake.raw)
        with self.assertRaises(a.AwgError): self.m.export('a'*32)
    def test_profile_secrets_not_saved(self):
        self.m.template(PROFILE);raw=(self.path/'awg-manager'/'clients.json').read_text()
        self.assertNotIn(OLD_PRIV,raw);self.assertNotIn(OLD_PSK,raw);self.assertNotIn(SERVER_PRIV,raw)
        self.assertEqual((self.path/'awg-manager'/'clients.json').stat().st_mode&0o777,0o600)
    def test_no_template(self):
        with self.assertRaises(a.AwgError): self.m.create('Pixel','b'*32)
        self.assertEqual(self.fake.writes,[])
    def test_wrong_profile(self):
        for config in (PROFILE.replace(SERVER_PUB,OTHER_PUB),PROFILE.replace(OLD_PSK,NEW_PSK),PROFILE+'\n[Peer]\nPublicKey='+NEW_PUB):
            with self.assertRaises(a.AwgError): self.m.template(config)
        self.assertEqual(self.fake.writes,[])
    def test_file_live_drift(self):
        self.m.template(PROFILE);self.fake.live.pop(OTHER_PUB)
        with self.assertRaises(a.AwgError): self.m.create('Pixel','b'*32)
        self.assertEqual(self.fake.writes,[])
    def test_failure_no_unconfirmed_export(self):
        self.m.template(PROFILE);self.fake.fail=True
        with self.assertRaises(a.AwgError): self.m.create('Pixel','b'*32)
        with self.assertRaises(a.AwgError): self.m.export('b'*32)
        self.assertEqual(self.fake.live,a.file_peers(a.section_config(BASE)[1]))
    def test_locked(self):
        self.m.template(PROFILE);self.fake.locked=True
        self.assertTrue(self.m.probe()['locked'])
        with self.assertRaises(a.AwgError):self.m.create('Pixel','c'*32)
        self.assertEqual(self.fake.writes,[])
    def test_probe_never_has_secrets(self):
        self.m.template(PROFILE);self.m.create('Pixel','a'*32)
        d=self.m.probe(); self.assertEqual(d['external'],2);self.assertEqual(d['peers'],3);self.assertEqual(d['rows'][0]['name'],'Pixel')
        raw=json.dumps(d)
        for k in (SERVER_PRIV,OLD_PRIV,NEW_PRIV,OLD_PSK,NEW_PSK,SERVER_PUB,OLD_PUB,NEW_PUB):self.assertNotIn(k,raw)
    def test_unknown_revoke(self):
        with self.assertRaises(a.AwgError):self.m.revoke('a'*32)
        self.assertEqual(self.fake.writes,[])
    def test_qr_roundtrip(self):
        from PIL import Image
        import zxingcpp
        self.m.template(PROFILE); config=self.m.create('Pixel','a'*32)
        image=self.m.qr('a'*32)
        barcode=zxingcpp.read_barcode(Image.open(io.BytesIO(image)))
        self.assertEqual(barcode.bytes,config.encode())
    def test_parse_live_commas(self):
        self.assertEqual(a.parse_live(NEW_PUB+'\t10.8.1.3/32, 10.8.1.4/32'),{NEW_PUB:('10.8.1.3/32','10.8.1.4/32')})
    def test_revoke_external_preserves_template(self):
        self.m.template(PROFILE)
        old_id=hashlib.sha256(OLD_PUB.encode()).hexdigest()
        with self.assertRaises(a.AwgError): self.m.revoke_existing(old_id)
        other_id=hashlib.sha256(OTHER_PUB.encode()).hexdigest()
        self.m.revoke_existing(other_id)
        self.assertIn(OLD_PUB,self.fake.live)
        self.assertNotIn(OTHER_PUB,self.fake.live)
    def test_bad_keys(self):
        with self.assertRaises(a.AwgError):a.key('bad')
    def test_multiple_allocations(self):
        self.assertEqual(a.allocate({'address':'10.8.1.1/24'},self.fake.live),'10.8.1.3/32')
    def test_block_unblock_restart_preserves_config_and_others(self):
        uid='a'*32;self.m.template(PROFILE);config=self.m.create('Pixel 10',uid)
        initial=dict(self.fake.live);self.m.set_access(uid,False)
        self.assertNotIn(NEW_PUB,self.fake.live);self.assertEqual({k:v for k,v in initial.items() if k!=NEW_PUB},self.fake.live)
        # Simulate the interface being recreated from the persisted server file.
        self.fake.live=a.file_peers(a.section_config(self.fake.raw)[1])
        restarted=a.Manager(self.path,self.fake);self.assertEqual(restarted.probe()['rows'][0]['status'],'blocked')
        self.assertIsNone(restarted.probe()['rows'][0]['traffic'])
        with self.assertRaises(a.AwgError): restarted.export(uid)
        restarted.set_access(uid,False);self.assertEqual(len(self.fake.writes),2)
        restarted.set_access(uid,True);self.assertEqual(restarted.export(uid),config);self.assertEqual(self.fake.live,initial)
        self.assertIn(NEW_PSK,self.fake.raw);self.assertIn('AdvancedSecurity = true',self.fake.raw)
        restarted.set_access(uid,True);self.assertEqual(len(self.fake.writes),3)
        restarted.set_access(uid,False);restarted.revoke(uid)
        self.assertEqual(restarted.probe()['rows'],[]);self.assertNotIn(NEW_PRIV,(self.path/'awg-manager'/'clients.json').read_text())
    def test_reserved_blocked_ip_cannot_be_reused(self):
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid);self.m.set_access(uid,False)
        self.fake.new_private=key(11);self.fake.new_public=key(12)
        second=self.m.create('Tablet','b'*32);self.assertIn('Address = 10.8.1.5/32',second)
        self.m.set_access(uid,True);self.assertEqual(self.fake.live[NEW_PUB],('10.8.1.3/32',))
        self.assertEqual(self.fake.live[key(12)],('10.8.1.5/32',))
    def test_block_failed_retry_and_crash_after_proven_removal(self):
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid)
        self.fake.fail=True
        with self.assertRaises(a.AwgError): self.m.set_access(uid,False)
        self.assertEqual(self.m.probe()['rows'][0]['status'],'retry_block')
        self.assertIn(NEW_PUB,self.fake.live);self.fake.fail=False
        # Mimic crash exactly after the live+file transaction, before client-state final save.
        original=self.m.save; calls=0
        def fail_final(p,doc):
            nonlocal calls;calls+=1
            if calls==2:raise OSError('simulated crash')
            original(p,doc)
        with patch.object(self.m,'save',side_effect=fail_final):
            with self.assertRaises(OSError):self.m.set_access(uid,False)
        restarted=a.Manager(self.path,self.fake);self.assertEqual(restarted.probe()['rows'][0]['status'],'blocked')
        restarted.set_access(uid,True);self.assertEqual(restarted.probe()['rows'][0]['status'],'active')
    def test_unblock_address_conflict_no_mutation(self):
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid);self.m.set_access(uid,False)
        self.fake.raw+='\n[Peer]\nPublicKey = '+key(13)+'\nAllowedIPs = 10.8.1.3/32\n';self.fake.live[key(13)]=('10.8.1.3/32',)
        before=len(self.fake.writes)
        with self.assertRaises(a.AwgError): self.m.set_access(uid,True)
        self.assertEqual(len(self.fake.writes),before)
    def test_protected_managed_template_cannot_change(self):
        uid='a'*32;self.m.template(PROFILE);config=self.m.create('Pixel',uid);self.m.template(config)
        self.assertTrue(self.m.probe()['rows'][0]['protected'])
        for action in (lambda:self.m.set_access(uid,False),lambda:self.m.revoke(uid)):
            with self.assertRaises(a.AwgError):action()
        self.assertEqual(len(self.fake.writes),1)
    def test_transfer_direction_failure_and_reset(self):
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid)
        self.assertEqual(self.m.probe()['rows'][0]['traffic'],{'upload':1024,'download':2048})
        self.fake.transfer_fail=True;self.assertIsNone(self.m.probe()['rows'][0]['traffic']);self.assertTrue(self.m.probe()['ready'])
        self.fake.transfer_fail=False;self.m.set_access(uid,False);self.assertIsNone(self.m.probe()['rows'][0]['traffic'])
        self.m.set_access(uid,True);self.assertEqual(self.m.probe()['rows'][0]['traffic'],{'upload':1024,'download':2048})
        for value in (NEW_PUB+' -1 0',NEW_PUB+' 18446744073709551616 0',NEW_PUB+' 1 2\n'+NEW_PUB+' 4 5'):
            with self.assertRaises(a.AwgError): a.parse_transfer(value)
    def test_conflicting_managed_settings_do_not_touch_peer(self):
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid)
        self.fake.raw=self.fake.raw.replace(NEW_PSK,key(14));before=len(self.fake.writes)
        self.assertEqual(self.m.probe()['rows'][0]['status'],'conflict')
        with self.assertRaises(a.AwgError):self.m.set_access(uid,False)
        with self.assertRaises(a.AwgError):self.m.revoke(uid)
        self.assertEqual(len(self.fake.writes),before)
    def test_transfer_does_not_hold_mutation_lock_and_drops_changed_snapshot(self):
        import threading
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid)
        reached=threading.Event();release=threading.Event();results=[];errors=[]
        def delayed(*args,data=None):
            if args==('awg','show',a.IFACE,'transfer'):
                reached.set();self.assertTrue(release.wait(5))
            return self.fake(*args,data=data)
        def probe():
            try:results.append(a.Manager(self.path,delayed).probe())
            except BaseException as e:errors.append(e)
        thread=threading.Thread(target=probe);thread.start();self.assertTrue(reached.wait(2))
        finished=threading.Event()
        def block():
            try:self.m.set_access(uid,False)
            except BaseException as e:errors.append(e)
            finally:finished.set()
        mutation=threading.Thread(target=block);mutation.start()
        try:self.assertTrue(finished.wait(1),'read-only counter command held mutation lock')
        finally:release.set();thread.join(6);mutation.join(6)
        self.assertFalse(errors);self.assertIsNone(results[0]['rows'][0]['traffic'])
    def test_upgrade_lock_allows_read_only_probe_but_refuses_mutation(self):
        import fcntl
        uid='a'*32;self.m.template(PROFILE);self.m.create('Pixel',uid)
        with (self.path/'awg-manager'/'upgrade.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            self.assertTrue(self.m.probe()['ready'])
            with self.assertRaises(a.AwgError): self.m.set_access(uid,False)
            with self.assertRaises(a.AwgError): self.m.revoke(uid)
        self.assertEqual(len(self.fake.writes),1)
    def test_unblock_crash_after_add_and_restart(self):
        uid='a'*32;self.m.template(PROFILE);config=self.m.create('Pixel',uid);self.m.set_access(uid,False)
        original=self.m.save;calls=0
        def fail_final(p,doc):
            nonlocal calls;calls+=1
            if calls==2:raise OSError('simulated crash')
            original(p,doc)
        with patch.object(self.m,'save',side_effect=fail_final):
            with self.assertRaises(OSError):self.m.set_access(uid,True)
        self.fake.live=a.file_peers(a.section_config(self.fake.raw)[1]);restarted=a.Manager(self.path,self.fake)
        self.assertEqual(restarted.probe()['rows'][0]['status'],'active');self.assertEqual(restarted.export(uid),config)
        writes=len(self.fake.writes);restarted.set_access(uid,True);self.assertEqual(len(self.fake.writes),writes)
    def test_template_receipt_bom_idempotency_no_private_key(self):
        uid='a'*32;self.assertFalse(self.m.template_receipt(uid)['saved'])
        self.m.template('\ufeff'+PROFILE,uid);self.assertTrue(self.m.template_receipt(uid)['saved']);self.assertFalse(self.fake.writes)
        state=self.path/'awg-manager'/'clients.json';before=state.read_bytes()
        self.m.template(PROFILE,uid);self.assertEqual(state.read_bytes(),before)
        self.assertNotIn(OLD_PRIV,state.read_text());self.assertNotIn(OLD_PSK,state.read_text());self.assertNotIn(SERVER_PRIV,state.read_text())
        with self.assertRaises(a.AwgError):self.m.template(PROFILE.replace('DNS = 1.1.1.1','DNS = 8.8.8.8'),uid)
        self.assertEqual(state.read_bytes(),before);self.assertTrue(self.m.template_receipt(uid)['saved'])
    def test_blank_or_wrong_template_does_not_change_existing(self):
        uid='a'*32;self.m.template(PROFILE,uid);state=self.path/'awg-manager'/'clients.json';original=state.read_bytes()
        for value in ('','  ','bad',PROFILE.replace(SERVER_PUB,OTHER_PUB)):
            with self.assertRaises(a.AwgError):self.m.template(value,'b'*32)
        self.assertEqual(state.read_bytes(),original);self.assertTrue(self.m.template_receipt(uid)['saved']);self.assertFalse(self.m.template_receipt('b'*32)['saved'])
    def test_receipt_read_is_independent_of_mutation_lock(self):
        import fcntl
        uid='a'*32;self.m.template(PROFILE,uid)
        with (self.path/'awg-manager'/'lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX);self.assertTrue(self.m.template_receipt(uid)['saved'])
if __name__=='__main__':unittest.main()
