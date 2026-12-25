import tempfile,unittest
from pathlib import Path
from unittest.mock import Mock, patch
import manager_domain as m
IP="8.8.8.8"; HOST="example-01.duckdns.org"
class ManagerDomainTest(unittest.TestCase):
    def test_exact_template(self):
        m.validate_old(m.old_https(IP),m.http_config(IP),IP)
        for variant in (m.old_https(IP).replace("ssl_verify_client on","ssl_verify_client off"),m.old_https(IP).replace("127.0.0.1:8790","127.0.0.1:9999"),m.old_https(IP)+"\ninclude custom.conf;"):
            with self.assertRaises(m.Error):m.validate_old(variant,m.http_config(IP),IP)
    def test_domain_rejects_injection(self):
        for s in ("x;include.evil","x.y\n","8.8.8.8","-x.test","x..test","*.test"):
            with self.assertRaises(m.Error):m.domain(s)
        self.assertEqual(m.domain(HOST),HOST)
    def test_new_vhost_protections_and_no_default(self):
        s=m.make_https(HOST)
        for t in (f"server_name {HOST};",f"/etc/letsencrypt/live/{HOST}/fullchain.pem","ssl_verify_client on;","ssl_verify_depth 1;","proxy_pass http://127.0.0.1:8790;","proxy_set_header Authorization $http_authorization;","obhodus_domain_limit"):
            self.assertIn(t,s)
        self.assertNotIn("default_server",s);self.assertNotIn("zone=obhodus_limit:",s)
    def test_mtls_required(self):
        m.required_tests(HOST,Mock(side_effect=[400,401,200]))
        for vals in ([200,401,200],[400,200,200],[400,401,500]):
            with self.assertRaises(m.Error):m.required_tests(HOST,Mock(side_effect=vals))
    def test_stage_reverts_created_files(self):
        with tempfile.TemporaryDirectory() as d:
            h=Path(d)/"http";s=Path(d)/"https";old=Path(d)/"old";old.write_text("unchanged")
            with patch.object(m,"NEW_HTTP",h),patch.object(m,"NEW",s):
                reloader=Mock()
                with self.assertRaises(m.Error):
                    m.stage(HOST,preflight_fn=Mock(),creator=m.create,reload_fn=reloader,command=Mock(),probe=Mock(side_effect=m.Error("bad")))
                self.assertFalse(h.exists());self.assertFalse(s.exists());self.assertEqual(old.read_text(),"unchanged")
                self.assertEqual(reloader.call_count,3)
    def test_preflight_failure_never_changes_anything(self):
        write=Mock()
        with self.assertRaises(m.Error):m.stage(HOST,preflight_fn=Mock(side_effect=m.Error("bad")),creator=write)
        write.assert_not_called()
    def test_stage_success_keeps_both_new_vhosts(self):
        with tempfile.TemporaryDirectory() as d:
            h=Path(d)/"http";s=Path(d)/"https"
            with patch.object(m,"NEW_HTTP",h),patch.object(m,"NEW",s):
                cert=Mock();check=Mock();m.stage(HOST,preflight_fn=Mock(),creator=m.create,reload_fn=Mock(),command=cert,probe=check)
                self.assertTrue(h.exists());self.assertTrue(s.exists());cert.assert_called_once();check.assert_called_once_with(HOST)
if __name__=="__main__":unittest.main()
