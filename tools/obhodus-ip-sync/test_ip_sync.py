import contextlib, io, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
import ip_sync as m

IP="8.8.8.8"; NEW="8.8.4.4"; LABEL="example-01"
TOKEN="00000000-0000-0000-0000-000000000000"
class TestSwitch(unittest.TestCase):
    def setUp(self):
        self._out=contextlib.redirect_stdout(io.StringIO())
        self._out.__enter__()
    def tearDown(self):
        self._out.__exit__(None,None,None)
    def test_check_does_not_update_or_read_token(self):
        q=Mock(side_effect=[{IP},set()]); u=Mock(); t=Mock()
        self.assertEqual(m.evaluate(LABEL,NEW,lookup=q,updater=u,token_reader=t),2)
        u.assert_not_called(); t.assert_not_called()
    def test_no_change(self):
        q=Mock(side_effect=[{IP},set()]); u=Mock(); t=Mock()
        self.assertEqual(m.evaluate(LABEL,IP,True,q,u,t),0)
        u.assert_not_called(); t.assert_not_called()
    def test_one_change(self):
        q=Mock(side_effect=[{IP},set(),{NEW},set()]); u=Mock(return_value="UPDATED"); t=Mock(return_value=TOKEN)
        self.assertEqual(m.evaluate(LABEL,NEW,True,q,u,t),0)
        u.assert_called_once_with(LABEL,TOKEN,NEW)
    def test_stale_resolver(self):
        q=Mock(side_effect=[{IP},set(),{IP}]); u=Mock(return_value="UPDATED")
        self.assertEqual(m.evaluate(LABEL,NEW,True,q,u,lambda:TOKEN),3)
    def test_aaaa_stops(self):
        u=Mock()
        with self.assertRaises(m.Problem): m.evaluate(LABEL,IP,True,Mock(side_effect=[{IP},{"2001:4860::1"}]),u)
        u.assert_not_called()
    def test_dns_failure_stops(self):
        u=Mock()
        with self.assertRaises(m.Problem): m.evaluate(LABEL,IP,True,Mock(side_effect=m.Problem("DNS")),u)
        u.assert_not_called()
    def test_ip_matches_route_and_interface(self):
        r=Mock(side_effect=[json.dumps([{"dev":"ens3","prefsrc":IP}]),json.dumps([{"addr_info":[{"family":"inet","local":IP}]}])])
        self.assertEqual(m.local_ip(r),IP)
    def test_nonpublic_address_rejected(self):
        for addr in ["127.0.0.1","192.168.1.1","100.64.0.1","224.0.0.1","0.0.0.0","203.0.113.1","999.1.1.1"]:
            with self.subTest(addr=addr),self.assertRaises(m.Problem): m.ipv4(addr)
    def test_not_assigned_stops(self):
        r=Mock(side_effect=[json.dumps([{"dev":"ens3","prefsrc":IP}]),json.dumps([{"addr_info":[{"family":"inet","local":NEW}]}])])
        with self.assertRaises(m.Problem): m.local_ip(r)
    def test_dns_servfail(self):
        with self.assertRaises(m.Problem): m.dns(LABEL+".duckdns.org","A",lambda *a:";; ->>HEADER<<- opcode: QUERY, status: SERVFAIL, id: 1")
    def test_dns_good_answer(self):
        h=LABEL+".duckdns.org"; raw=f";; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1\n{h}. 60 IN A {NEW}"
        self.assertEqual(m.dns(h,"A",lambda *a:raw),{NEW})
    def test_dns_no_aaaa(self):
        self.assertEqual(m.dns(LABEL+".duckdns.org","AAAA",lambda *a:";; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1"),set())
    def test_token_permission_and_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"token";p.write_text(TOKEN);p.chmod(0o644)
            with self.assertRaises(m.Problem): m.read_token(p)
            p.chmod(0o600); self.assertEqual(m.read_token(p),TOKEN)
            l=Path(d)/"alias";l.symlink_to(p)
            with self.assertRaises(m.Problem): m.read_token(l)
    def test_domain_injection_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config"
            for bad in ["abc,other","abc.duckdns.org","x&ip=5.5.5.5","",None]:
                p.write_text(json.dumps({"provider":"duckdns","subdomain":bad}))
                with self.assertRaises(m.Problem): m.read_config(p)
            p.write_text(json.dumps({"provider":"duckdns","subdomain":LABEL}))
            self.assertEqual(m.read_config(p),LABEL)
    def test_api_verifies_ip_and_aaaa(self):
        for reply,ok in [(f"OK\n{NEW}\n\nUPDATED\n",True),(f"OK\n{IP}\n\nUPDATED\n",False),(f"OK\n{NEW}\n2001:4860::1\nUPDATED\n",False),("KO\n",False)]:
            opener=MagicMock(); ctx=opener.open.return_value.__enter__.return_value
            ctx.read.return_value=reply.encode()
            with patch.object(m.urllib.request,"build_opener",return_value=opener):
                if ok: self.assertEqual(m.update_duck(LABEL,TOKEN,NEW),"UPDATED")
                else:
                    with self.assertRaises(m.Problem):m.update_duck(LABEL,TOKEN,NEW)
    def test_api_errors_never_print_token(self):
        opener=Mock();opener.open.side_effect=OSError(TOKEN)
        with patch.object(m.urllib.request,"build_opener",return_value=opener):
            with self.assertRaises(m.Problem) as e: m.update_duck(LABEL,TOKEN,NEW)
            self.assertNotIn(TOKEN,str(e.exception))
if __name__=="__main__": unittest.main()
