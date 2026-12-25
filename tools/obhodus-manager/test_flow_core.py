import base64, http.client, json, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import manager as m

class FlowCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d=Path(self.tmp.name)
        cfg=d/'config.json'
        cfg.write_text('{"provider":"duckdns","subdomain":"example-flow"}')
        script=d/'ip_sync.py';script.write_text("# test only")
        for key,val in (('FLOW_CORE_CONFIG',cfg),('FLOW_CORE_SCRIPT',script),('STATE',d)):
            p=patch.object(m,key,val);p.start();self.addCleanup(p.stop)
    def test_check_live_and_mismatch(self):
        services='ghostlane-mts.service active\nobhodus-reserve-ktalk.service active\namnezia-awg2 running: true\n'
        for code,msg,dns in ((0,'DNS MATCH — ничего менять не нужно','Совпадает'),(2,'DNS UPDATE REQUIRED — проверка без изменений','Ожидает обновления')):
            with patch.object(m.subprocess,'run',side_effect=[SimpleNamespace(returncode=code,stdout='VPS IPv4: 8.8.4.4\n'+msg+'\n'+services),SimpleNamespace(returncode=0,stdout='active\nactive\n')]) as run:
                self.assertEqual(m.flow_core_health(),{'ip':'8.8.4.4','dns':dns,'sync':'Активна','vpn':'Службы запущены'})
                calls=[x.args[0] for x in run.call_args_list]
                self.assertEqual(calls[0],['/usr/bin/python3',str(m.FLOW_CORE_SCRIPT),'check'])
                self.assertEqual(calls[1],['systemctl','is-active','obhodus-ip-watch.service','obhodus-ip-sync.timer'])
    def test_missing_config_no_shell(self):
        m.FLOW_CORE_CONFIG.write_text('{"provider":"duckdns","subdomain":"bad.domain"}')
        with patch.object(m.subprocess,'run') as run:
            self.assertEqual(m.flow_core_health()['dns'],'Не проверено')
            run.assert_not_called()
    def test_timeout_unknown_no_leak(self):
        with patch.object(m.subprocess,'run',side_effect=subprocess.TimeoutExpired('check',12)):
            self.assertEqual(m.flow_core_health(),{'ip':'—','dns':'Не проверено','sync':'Не проверено','vpn':'Не проверено'})
    def test_panel_canonical_provider_link(self):
        m.set_billing('123456','2027-01-02','560')
        panel=m.flow_core_panel()
        self.assertIn('href="https://play2go.cloud/me/virtual-services/123456"',panel)
        self.assertIn('Сменить IP',panel)
        self.assertIn('noopener noreferrer',panel)
        self.assertNotIn('<form',panel)
        self.assertNotIn('token',panel)
    def test_endpoint_requires_auth(self):
        srv=m.ThreadingHTTPServer(('127.0.0.1',0),m.Handler);srv.password='fixture';srv.csrf='test'
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        def request(auth):
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            headers={'Host':'127.0.0.1:8790'}
            if auth:headers['Authorization']='Basic '+base64.b64encode(b'admin:fixture').decode()
            c.request('GET','/?view=flow-core',headers=headers)
            r=c.getresponse();out=r.status,r.read(),r.getheader('Cache-Control');c.close();return out
        with patch.object(m,'flow_core_health',return_value={'ip':'—','dns':'Не проверено','sync':'Не проверено','vpn':'Не проверено'}) as health:
            self.assertEqual(request(False)[0],401);health.assert_not_called()
            self.assertEqual(request(True)[0],200);health.assert_called_once()
            self.assertEqual(request(True)[2],'no-store')

if __name__=='__main__':unittest.main()
