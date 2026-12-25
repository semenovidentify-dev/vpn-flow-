import json,tempfile,unittest
from pathlib import Path
import audit_live as a
class AuditTest(unittest.TestCase):
    def test_address_references_no_secret_contents(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.yaml";p.write_text("endpoint: 8.8.8.8\nsecret: PRIVATE_KEY_VALUE")
            q=Path(d)/"not.yaml";q.write_text("8.8.8.80\n18.8.8.8\n")
            self.assertEqual(a.list_refs("8.8.8.8",[p,q]),[str(p)])
            self.assertNotIn("PRIVATE_KEY_VALUE",str(a.list_refs("8.8.8.8",[p,q])))
    def test_bindings_sanitize_fields(self):
        b=a.bindings(json.dumps({"34429/udp":[{"HostIp":"0.0.0.0","HostPort":"34429","Secret":"no"}],"bad":[{"HostPort":"1"}],"22/tcp":[{"HostIp":"malicious","HostPort":"22"}]}))
        self.assertEqual(b,[{"container_port":"34429/udp","host_ip":"0.0.0.0","host_port":34429}])
    def test_nginx_flags(self):
        c="ssl_verify_client on;\nssl_client_certificate /ca;\nproxy_pass http://127.0.0.1:8790;\nproxy_set_header Authorization $http_authorization;"
        self.assertTrue(all(a.nginx_flags(c).values()))
        self.assertFalse(a.nginx_flags("ssl_verify_client off;")["mtls_required"])
    def test_snapshot_on_unknown_commands(self):
        with tempfile.TemporaryDirectory() as d:
            s=a.snapshot(lambda *args:None,Path(d));self.assertIsNone(s["default_ipv4"]);self.assertEqual(s["old_ipv4_refs"],[])
    def test_full_fixture(self):
        def run(*cmd):
            if cmd[:4]==("ip","-j","-4","route"):return json.dumps([{"dev":"ens3","prefsrc":"8.8.8.8"}])
            if cmd[:4]==("ip","-j","-4","addr"):return json.dumps([{"addr_info":[{"local":"8.8.8.8"}]}])
            if cmd[0]=="systemctl":return "active\n"
            return None
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); f=root/"etc/ghostlane-rtc/mts.yaml";f.parent.mkdir(parents=True);f.write_text("8.8.8.8\nkey: private-secret")
            s=a.snapshot(run,root)
            self.assertEqual(s["default_ipv4"],"8.8.8.8");self.assertEqual(s["old_ipv4_refs"],[str(f)]);self.assertNotIn("private-secret",json.dumps(s))
if __name__=="__main__":unittest.main()
