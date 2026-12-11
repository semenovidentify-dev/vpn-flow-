"""Exercise the prepared Android core over actual loopback HTTP; no Telegram account."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = "http://127.0.0.1:47822"
PYTHON = Path(__file__).parent / "app/src/main/python"

class NativeHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.log = tempfile.TemporaryFile()
        env = dict(os.environ, PYTHONPATH=str(PYTHON))
        for key in ("SALESFLOW_TG_API_ID", "SALESFLOW_TG_API_HASH"):
            env.pop(key, None)
        cls.proc = subprocess.Popen([sys.executable, "-c", "import native_entry,sys; native_entry.run(sys.argv[1])", cls.tmp.name], env=env, stdout=cls.log, stderr=cls.log)
        try:
            for _ in range(100):
                try:
                    cls.token = json.loads((Path(cls.tmp.name)/"secrets.json").read_text())["web_token"]
                    with urllib.request.urlopen(BASE+"/api/android/proof?nonce="+"A"*32, timeout=1) as r:
                        assert r.status == 200
                    break
                except (OSError, KeyError, ValueError):
                    if cls.proc.poll() is not None: raise RuntimeError("core exited")
                    time.sleep(.1)
            else: raise RuntimeError("core did not start")
            cls.client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        if cls.proc.poll() is None:
            cls.proc.terminate()
            try: cls.proc.wait(timeout=3)
            except subprocess.TimeoutExpired: cls.proc.kill(); cls.proc.wait()
        cls.log.close()
        cls.tmp.cleanup()

    def call(self, path, body=None, method=None, origin=BASE, client=None):
        headers = {"Content-Type":"application/json"}
        if origin is not None: headers["Origin"]=origin
        data = None if body is None else json.dumps(body).encode()
        request=urllib.request.Request(BASE+path, data=data, method=method, headers=headers)
        with (client or self.client).open(request,timeout=5) as r:
            return r.read()

    def test_01_proof_and_access(self):
        nonce="A"*32
        expected=hmac.new(self.token.encode(),nonce.encode(),hashlib.sha256).hexdigest()
        self.assertEqual(self.call("/api/android/proof?nonce="+nonce).decode(),expected)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call("/api/state")
        self.assertEqual(e.exception.code,403)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call("/?t="+self.token)
        self.assertEqual(e.exception.code,403)
        from http.cookiejar import Cookie
        jar=next(h.cookiejar for h in self.client.handlers if isinstance(h,urllib.request.HTTPCookieProcessor))
        jar.set_cookie(Cookie(0,"sf_token",self.token,None,False,"127.0.0.1",False,False,"/",True,False,None,True,None,None,{"HttpOnly":None},False))
        self.assertIn(b"Sales Flow",self.call("/"))
        with self.client.open(BASE+"/") as response:
            self.assertEqual(response.headers["Cache-Control"],"no-store")
            self.assertEqual(response.headers["Referrer-Policy"],"no-referrer")
            self.assertIn("frame-ancestors 'none'",response.headers["Content-Security-Policy"])

    def test_02_state_and_static(self):
        state=json.loads(self.call("/api/state"))
        self.assertEqual(state["telegram"]["state"],"no_api")
        self.assertFalse(state["running"])
        self.assertIn(b"/api/android/phone",self.call("/static/app.js"))
        self.assertIn("providers",json.loads(self.call("/api/catalog")))

    def test_03_settings_round_trip(self):
        self.call("/api/settings",{"profile":{"name":"Test Owner"},"filters":{"min_budget":12000}},method="PUT")
        result=json.loads(self.call("/api/settings"))
        self.assertEqual(result["profile"]["name"],"Test Owner")
        self.assertEqual(result["filters"]["min_budget"],12000)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call("/api/settings",{"profile":{"name":"bad"}},method="PUT",origin="https://example.invalid")
        self.assertEqual(e.exception.code,403)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call("/api/settings",{},method="PUT",origin=None)
        self.assertEqual(e.exception.code,403)

    def test_04_engine_and_login_preconditions(self):
        for path,body in (("/api/engine",{"running":True}),("/api/android/phone",{"phone":"+79991234567"}),("/api/android/code",{"code":"12345"})):
            with self.assertRaises(urllib.error.HTTPError) as e: self.call(path,body)
            self.assertEqual(e.exception.code,400)
        self.assertFalse(json.loads(self.call("/api/state"))["running"])

    def test_05_diagnostics(self):
        self.assertIn("latency_seconds",json.loads(self.call("/api/diagnostics")))

    def test_06_invalid_api_id_and_reset_preconditions(self):
        for path,body in (("/api/telegram/api",{"api_id":0,"api_hash":"a"*32}),("/api/android/reset-api",{"confirm":True})):
            with self.assertRaises(urllib.error.HTTPError) as e:self.call(path,body)
            self.assertEqual(e.exception.code,400)

if __name__=="__main__":
    unittest.main(verbosity=2)
