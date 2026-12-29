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
        self.raw=BASE; self.live=a.file_peers(a.section_config(BASE)[1]);self.writes=[];self.locked=False;self.fail=False
    def __call__(self,*args,data=None):
        if args==('cat',a.CONFIG): return self.raw
        if args==('awg','show',a.IFACE,'allowed-ips'): return '\n'.join(k+'\t'+' '.join(v) for k,v in self.live.items())
        if args==('awg','show',a.IFACE,'public-key'): return SERVER_PUB+'\n'
        if args==('awg','show',a.IFACE,'listen-port'): return '51820\n'
        if args==('awg','show',a.IFACE,'latest-handshakes'): return OLD_PUB+'\t'+str(int(time.time()))+'\n'
        if args==('awg','--version'): return 'amneziawg-tools v3.1.20260812 - https://amnezia.org\n'
        if args==('awg','pubkey'): return {SERVER_PRIV:SERVER_PUB,OLD_PRIV:OLD_PUB,NEW_PRIV:NEW_PUB}[data.strip()]+'\n'
        if args==('awg','genkey'): return NEW_PRIV+'\n'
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
if __name__=='__main__':unittest.main()
