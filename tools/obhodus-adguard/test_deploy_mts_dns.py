import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,MagicMock
import deploy_mts_dns as d

class MtsTrial(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        self.home=root/"manager";self.state=root/"state";self.optin=root/"markers"
        for p in (self.home,self.state,self.optin):p.mkdir(mode=0o755)
        self.folder=self.state/"core-staging"/"core-test123";self.folder.mkdir(parents=True)
        self.candidate=root/"candidate";self.candidate.write_bytes(b"fixture")
        (self.optin/"enable-ktalk").write_bytes(b"1\n")
        (self.state/"attached").write_text("1"*64+"\n")
        helpers={}
        for name in d.HELPERS:
            p=self.home/name;p.write_bytes(b"fixture helper");helpers[name]=d.hash_bytes(p.read_bytes())
        for name,val in {"HOME":self.home,"STATE":self.state,"OPTIN":self.optin,"HELPERS":helpers}.items():
            m=patch.object(d,name,val);m.start();self.addCleanup(m.stop)
        m=patch.object(d,"dns_ready",return_value=True);self.dns=m.start();self.addCleanup(m.stop)
        self.calls=[]
        def helper(name,*args,capture=False):
            self.calls.append((name,args))
            if name=="stage_core.py":
                require=MagicMock()
                require.stdout="STAGED ONLY: "+str(self.folder)+"\n"
                return require
            if args[0]=="activate":self.assertEqual((self.optin/d.MARKER).read_bytes(),b"1\n")
            if args[0]=="rollback":(self.state/"attached").write_text("1"*64+"\n")
        m=patch.object(d,"helper",side_effect=helper);self.helper=m.start();self.addCleanup(m.stop)
    def test_trial_uses_existing_stage_and_activation(self):
        d.trial(self.candidate)
        self.assertEqual(self.calls[0][0],"stage_core.py")
        self.assertEqual(self.calls[1],("activate_core.py",("activate",self.folder.name)))
        self.assertEqual((self.optin/d.MARKER).stat().st_mode&0o777,0o644)
        d.confirm()
        self.assertEqual(self.calls[-1],("activate_core.py",("confirm","--operator-verified")))
    def test_unavailable_dns_never_touches_manager(self):
        self.dns.return_value=False
        with self.assertRaises(RuntimeError):d.trial(self.candidate)
        self.assertFalse(self.helper.called)
        self.assertFalse((self.optin/d.MARKER).exists())
    def test_activation_failure_clears_marker(self):
        stages=MagicMock(stdout="STAGED ONLY: "+str(self.folder)+"\n")
        self.helper.side_effect=[stages,RuntimeError("fixture activation fault")]
        with self.assertRaises(RuntimeError):d.trial(self.candidate)
        self.assertFalse((self.optin/d.MARKER).exists())
    def test_unexpected_staging_path_never_activates(self):
        self.helper.side_effect=None
        self.helper.return_value=MagicMock(stdout="STAGED ONLY: /tmp/other\n")
        with self.assertRaises(RuntimeError):d.trial(self.candidate)
        self.assertEqual(self.helper.call_count,1)
        self.assertFalse((self.optin/d.MARKER).exists())
    def test_rollback_allowed_when_ktalk_marker_removed(self):
        d.trial(self.candidate)
        (self.optin/"enable-ktalk").unlink()
        d.rollback()
        self.assertFalse((self.optin/d.MARKER).exists())
        self.assertEqual(self.calls[-1],("activate_core.py",("rollback",)))
    def test_confirmed_candidate_not_falsely_rolled_back(self):
        d.trial(self.candidate)
        (self.state/"attached").write_text(d.BINARY_SHA+"\n")
        with self.assertRaises(RuntimeError):d.rollback()
        self.assertTrue((self.optin/d.MARKER).exists())
    def test_changed_helper_aborts(self):
        (self.home/"activate_core.py").write_text("different")
        with self.assertRaises(RuntimeError):d.trial(self.candidate)
        self.assertFalse(self.helper.called)

if __name__=="__main__":unittest.main()
