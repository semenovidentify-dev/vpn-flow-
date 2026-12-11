import http.client,json,threading,unittest
from http.server import ThreadingHTTPServer
from gateway import handler_factory
class Tests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        def upstream(path,body=None):
            self.calls.append((path,body))
            if path=="/api/state":
                return {"running":True,"telegram":{"state":"online","user":"private"},"mode":"approve","counts":{"today":{"found":3,"sent":1}},"sources":["private"]}
            if path=="/api/diagnostics":
                return {"uptime_s":60,"rss_mb":50,"cpu_avg_percent":1.2,
                        "events":[{"detail":"PRIVATE"}],
                        "latency_seconds":{"publish_to_detect":{"n":3,"p50":0.2,"p95":0.5},
                        "analyze":{"n":0,"p95":99},"notify":{"n":1,"p95":"secret"}}}
            return {"running":False}
        self.s=ThreadingHTTPServer(("127.0.0.1",0),handler_factory("a"*43,upstream))
        self.t=threading.Thread(target=self.s.serve_forever,daemon=True); self.t.start()
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.t.join()
    def req(self,method,path,auth=True,body=None,headers=None):
        h={"Authorization":"Bearer "+"a"*43} if auth else {}
        h.update(headers or {})
        c=http.client.HTTPConnection("127.0.0.1",self.s.server_port,timeout=3)
        try:
            c.request(method,path,body,h);r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()
    def test_auth(self):
        self.assertEqual(self.req("GET","/v1/status",False)[0],401)
        self.assertEqual(self.calls,[])
    def test_status(self):
        self.assertEqual(self.req("GET","/v1/status"),(200,{"running":True,"telegram":"online","mode":"approve","found_today":3,"sent_today":1}))
    def test_not_proxy(self):
        for p in ("/api/settings","/v1/status?token=abc","/v1/start","/v1/stop"):
            self.assertEqual(self.req("GET",p)[0],404)
        self.assertEqual(self.calls,[])
    def test_stop(self):
        self.assertEqual(self.req("POST","/v1/stop",body=b"{}",headers={"Content-Type":"application/json"}),(200,{"running":False}))
        self.assertEqual(self.calls,[("/api/engine",b'{"running":false}')])
    def test_origin_body(self):
        self.assertEqual(self.req("GET","/v1/status",headers={"Origin":"https://example.com"})[0],403)
        self.assertEqual(self.req("POST","/v1/stop",body=b"{}",headers={"Content-Type":"text/plain"})[0],400)
        self.assertEqual(self.calls,[])

    def test_bad_token(self):
        self.assertEqual(self.req("GET","/v1/status",headers={"Authorization":"Bearer wrong"})[0],401)
        self.assertEqual(self.calls,[])
    def test_get_body(self):
        self.assertEqual(self.req("GET","/v1/status",body=b"{}")[0],400)
        self.assertEqual(self.calls,[])
    def test_unavailable(self):
        def broken(*args): raise RuntimeError("private secret")
        self.s.RequestHandlerClass=handler_factory("a"*43,broken)
        self.assertEqual(self.req("GET","/v1/status"),(503,{"error":"local core unavailable"}))

    def test_diagnostics_minimal(self):
        code,data=self.req("GET","/v1/diagnostics")
        self.assertEqual(code,200)
        self.assertEqual(data["latency_seconds"]["publish_to_detect"],{"n":3,"p50":0.2,"p95":0.5})
        self.assertEqual(data["latency_seconds"]["analyze"],{"n":0,"p50":None,"p95":None})
        self.assertIsNone(data["latency_seconds"]["notify"]["p95"])
        self.assertNotIn("events",data)
        self.assertNotIn("PRIVATE",json.dumps(data))
    def test_diagnostics_auth(self):
        self.assertEqual(self.req("GET","/v1/diagnostics",False)[0],401)
        self.assertEqual(self.calls,[])

    def test_unrecognized_fields_not_exposed(self):
        from gateway import safe_state
        result=safe_state({"telegram":{"state":"SECRET"},"mode":"PRIVATE","counts":{"today":{"found":True,"sent":-1}}})
        self.assertEqual(result,{"running":False,"telegram":"unknown","mode":"unknown","found_today":0,"sent_today":0})
