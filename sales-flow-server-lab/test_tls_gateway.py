import http.client,json,os,shutil,socket,ssl,subprocess,tempfile,threading,unittest
from pathlib import Path
from gateway import BoundedGateway,handler_factory,tls_context

@unittest.skipUnless(shutil.which("openssl"),"openssl required for test certificates")
class TLSGatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        d=Path(cls.tmp.name)
        cls.cert,cls.key=d/"cert.pem",d/"key.pem"
        cfg=d/"openssl.cnf"
        cfg.write_text("[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n[dn]\nCN=localhost\n[ext]\nsubjectAltName=DNS:localhost,IP:127.0.0.1\nbasicConstraints=critical,CA:TRUE\n")
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
            "-keyout",str(cls.key),"-out",str(cls.cert),"-config",str(cfg)],
            check=True,capture_output=True)
        cls.key.chmod(0o600)
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def setUp(self):
        self.calls=[]
        def upstream(path,body=None):
            self.calls.append(path)
            return {"running":True,"telegram":{"state":"online"}}
        self.s=BoundedGateway(0,handler_factory("a"*43,upstream),tls=tls_context(self.cert,self.key),max_workers=2)
        self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start()
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.t.join()
    def request(self,ctx,token="a"*43):
        c=http.client.HTTPSConnection("127.0.0.1",self.s.server_port,context=ctx,timeout=3)
        try:
            c.request("GET","/v1/status",headers={"Authorization":"Bearer "+token})
            r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()
    def test_trusted_tls_and_auth(self):
        ctx=ssl.create_default_context(cafile=str(self.cert))
        self.assertEqual(self.request(ctx)[0],200)
        self.assertEqual(self.request(ctx,"wrong")[0],401)
        self.assertEqual(self.calls,["/api/state"])
    def test_untrusted_certificate_denied(self):
        with self.assertRaises(ssl.SSLError): self.request(ssl.create_default_context())
        self.assertEqual(self.calls,[])
    def test_plaintext_rejected(self):
        c=http.client.HTTPConnection("127.0.0.1",self.s.server_port,timeout=3)
        try:
            c.request("GET","/v1/status",headers={"Authorization":"Bearer "+"a"*43})
            with self.assertRaises((OSError,http.client.HTTPException)):c.getresponse()
        finally:c.close()
        self.assertEqual(self.calls,[])
    def test_partial_config_rejected(self):
        with self.assertRaises(ValueError): tls_context(self.cert,None)
    def test_unsafe_key_permissions(self):
        try:
            self.key.chmod(0o644)
            with self.assertRaises(ValueError): tls_context(self.cert,self.key)
        finally:self.key.chmod(0o600)
    def test_slow_handshake_does_not_block_second_client(self):
        stalled=socket.create_connection(("127.0.0.1",self.s.server_port),timeout=2)
        try:
            self.assertEqual(self.request(ssl.create_default_context(cafile=str(self.cert)))[0],200)
        finally:stalled.close()
