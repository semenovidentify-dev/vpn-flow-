"""Offline integration test: actual Sales Flow subprocess, DB and gateway.
Never uses the owner's profile, Telegram account, API credentials or bot.
"""
import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from gateway import BoundedGateway, handler_factory, upstream_private

CORE=Path(__file__).resolve().parent.parent/"sales-flow-rc2"

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]

class CoreIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir='/tmp' if sys.platform=='darwin' else None)
        self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name)
        self.port=free_port()
        self.token=secrets.token_urlsafe(32)
        self.proc=None
        self.addCleanup(self.stop_core)
        self.env={k:v for k,v in os.environ.items() if not k.startswith("SALESFLOW_")}
        self.env.update(SALESFLOW_HOME=str(self.home),SALESFLOW_PORT=str(self.port),PYTHONUNBUFFERED="1")
        if (CORE/"sf/_build_secrets.py").exists():
            raise RuntimeError("Integration requires a credential-free source tree")
        (self.home/"settings.json").write_text(json.dumps({"running":True,"mode":"approve",
            "owner_username":"integration_private_owner","bot_chat_title":"integration_private_chat"}))
        self.start_core()
        self.gateway=BoundedGateway(0,handler_factory(self.token,
            lambda path,body=None:upstream_private(self.home,self.port,path,body)))
        self.thread=threading.Thread(target=self.gateway.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_gateway)

    def start_core(self):
        self.proc=subprocess.Popen([sys.executable,"-m","sf","run"],cwd=CORE,env=self.env,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            if self.proc.poll() is not None:
                self.fail("Core exited during startup")
            try:
                state=upstream_private(self.home,self.port,"/api/state")
                if state["telegram"]["state"]=="no_api":
                    self.assertFalse(state["bot"]["has_token"])
                    return
            except (OSError,ValueError,KeyError):
                pass
            time.sleep(.1)
        self.fail("Credential-free core did not become ready")

    def stop_core(self):
        if self.proc is None:return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill();self.proc.wait(timeout=5)
                self.fail("Core did not stop cleanly")
        self.assertEqual(self.proc.returncode,0)
        self.proc=None

    def stop_gateway(self):
        self.gateway.shutdown();self.gateway.server_close();self.thread.join(timeout=3)

    def req(self,path,method="GET",token=None,body=None):
        headers={"Authorization":"Bearer "+(self.token if token is None else token)}
        if body is not None:headers["Content-Type"]="application/json"
        conn=http.client.HTTPConnection("127.0.0.1",self.gateway.server_port,timeout=8)
        try:
            conn.request(method,path,body,headers)
            res=conn.getresponse()
            return res.status,json.loads(res.read())
        finally:conn.close()

    def test_real_process_lifecycle(self):
        code,state=self.req("/v1/status")
        self.assertEqual(code,200)
        self.assertEqual((self.home/"remote.sock").stat().st_mode & 0o777,0o600)
        self.assertEqual(state,{"running":True,"telegram":"no_api","mode":"approve","found_today":0,"sent_today":0})
        self.assertEqual(self.req("/v1/status",token="wrong")[0],401)
        self.assertEqual(self.req("/api/settings")[0],404)
        code,diag=self.req("/v1/diagnostics")
        self.assertEqual(code,200)
        self.assertNotIn("events",diag)
        self.assertEqual(diag["latency_seconds"]["publish_to_detect"],{"n":0,"p50":None,"p95":None})
        self.assertNotIn("integration_private",json.dumps([state,diag]))
        self.assertEqual(self.req("/v1/stop","POST",body=b"{}"),(200,{"running":False}))
        self.assertFalse(upstream_private(self.home,self.port,"/api/state")["running"])
        self.assertFalse(json.loads((self.home/"settings.json").read_text())["running"])
        self.stop_core()
        self.assertFalse((self.home/"remote.sock").exists())
        self.assertEqual(self.req("/v1/status"),(503,{"error":"local core unavailable"}))
        self.start_core()
        self.assertFalse(self.req("/v1/status")[1]["running"])

if __name__=="__main__":
    unittest.main(verbosity=2)
