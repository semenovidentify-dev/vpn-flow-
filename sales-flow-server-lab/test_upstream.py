"""Real loopback HTTP round trips without Telegram account or network."""
import json, tempfile, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from gateway import upstream

class UpstreamTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name)
        (self.home/"secrets.json").write_text(json.dumps({"web_token":"b"*43}))
        self.calls=[]
        calls=self.calls
        class Core(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def handle_request(self):
                body=self.rfile.read(int(self.headers.get("Content-Length","0")))
                calls.append((self.path,self.headers.get("Cookie"),self.headers.get("Origin"),body))
                if self.path=="/redirect":
                    self.send_response(302);self.send_header("Location","/secret");self.end_headers();return
                data=json.dumps({"running":False}).encode()
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
            do_GET=handle_request
            do_POST=handle_request
        self.s=ThreadingHTTPServer(("127.0.0.1",0),Core)
        self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start()
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.t.join();self.tmp.cleanup()
    def test_real_request(self):
        self.assertEqual(upstream(self.home,self.s.server_port,"/api/state"),{"running":False})
        self.assertEqual(self.calls,[("/api/state","sf_token="+"b"*43,f"http://127.0.0.1:{self.s.server_port}",b"")])
    def test_real_stop(self):
        self.assertEqual(upstream(self.home,self.s.server_port,"/api/engine",b'{"running":false}'),{"running":False})
        self.assertEqual(self.calls[0][3],b'{"running":false}')
    def test_redirect_denied(self):
        with self.assertRaises(Exception): upstream(self.home,self.s.server_port,"/redirect")
        self.assertEqual([x[0] for x in self.calls],["/redirect"])
    def test_invalid_local_token(self):
        (self.home/"secrets.json").write_text(json.dumps({"web_token":"bad"}))
        with self.assertRaises(ValueError): upstream(self.home,self.s.server_port,"/api/state")
        self.assertEqual(self.calls,[])
