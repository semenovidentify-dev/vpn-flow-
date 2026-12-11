import json,socket,tempfile,unittest
from pathlib import Path
from preflight import inspect

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name)
        self.token=self.home/"pairing"
        self.secret=self.home/"secrets.json"
        self.secret.write_text('{"web_token":"SECRET"}')
        self.secret.chmod(0o600)
        self.token.write_text("a"*43)
        self.token.chmod(0o600)
        self.calls=[]
    def fake(self,home,port,path):
        self.calls.append(path)
        return {"running":False,"telegram":{"state":"no_api","user":"PRIVATE"},
                "mode":"approve","counts":{"today":{"found":0,"sent":0}},"sources":["PRIVATE"]}
    def report(self):
        return inspect(self.home,self.token,47824,call=self.fake)
    def test_missing_socket_no_request(self):
        r=self.report()
        self.assertEqual(r["checks"]["ipc"],"missing")
        self.assertEqual(self.calls,[])
    def test_private_socket_redacted_status(self):
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(str(self.home/"remote.sock"))
            (self.home/"remote.sock").chmod(0o600)
            r=self.report()
        self.assertEqual(r["checks"]["core"],"ok")
        self.assertEqual(self.calls,["/api/state"])
        self.assertEqual(r["core_state"]["telegram"],"no_api")
        out=json.dumps(r)
        for value in ("PRIVATE","SECRET","a"*43,str(self.home)):
            self.assertNotIn(value,out)
    def test_unsafe_pairing_token(self):
        self.token.chmod(0o644)
        self.assertEqual(self.report()["checks"]["pairing_token"],"unsafe")
    def test_symlink_rejected(self):
        self.token.unlink()
        self.token.symlink_to(self.secret)
        self.assertEqual(self.report()["checks"]["pairing_token"],"unsafe")
    def test_invalid_token(self):
        self.token.write_text("invalid")
        self.assertEqual(self.report()["checks"]["pairing_token"],"invalid")
    def test_partial_tls_configuration(self):
        r=inspect(self.home,self.token,47824,cert=self.home/"missing",call=self.fake)
        self.assertEqual(r["checks"]["tls"],"invalid")
