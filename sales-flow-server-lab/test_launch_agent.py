import os, plistlib, tempfile, unittest
from pathlib import Path
from prepare_launch_agent import prepare, build_plist, LABEL

class LaunchAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name)
        self.state=self.home/".salesflow-remote"
        self.state.mkdir(mode=0o700)
        self.token=self.state/"token"
        self.token.write_text("a"*43)
        self.token.chmod(0o600)
        self.source=self.home/"source.py"
        self.source.write_text("# gateway")
        self.python=Path("/usr/bin/python3")
        self.core=self.home/"Core With Spaces"
    def tearDown(self):
        self.tmp.cleanup()
    def install(self):
        return prepare(self.home,self.python,self.source,self.core)
    def test_plist_and_permissions(self):
        p=self.install()
        cfg=plistlib.loads(p.read_bytes())
        self.assertEqual(cfg["Label"],LABEL)
        self.assertTrue(cfg["KeepAlive"])
        self.assertTrue(cfg["RunAtLoad"])
        self.assertEqual(cfg["ThrottleInterval"],15)
        self.assertEqual(cfg["Umask"],0o077)
        self.assertIn(str(self.core),cfg["ProgramArguments"])
        self.assertEqual(cfg["ProgramArguments"][cfg["ProgramArguments"].index("--core-port")+1],"47824")
        self.assertNotIn("a"*43,p.read_text())
        self.assertEqual((self.state/"gateway.py").read_text(),"# gateway")
        for path in (p,self.state/"gateway.py",self.state/"gateway.log"):
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
    def test_no_overwrite(self):
        p=self.install()
        before=p.read_bytes()
        with self.assertRaises(FileExistsError): self.install()
        self.assertEqual(p.read_bytes(),before)
        self.assertEqual(self.token.read_text(),"a"*43)
    def test_token_permission_rejected(self):
        self.token.chmod(0o644)
        with self.assertRaises(ValueError): self.install()
        self.assertFalse((self.state/"gateway.py").exists())
    def test_token_symlink_rejected(self):
        self.token.unlink()
        self.token.symlink_to(self.source)
        with self.assertRaises(ValueError): self.install()
    def test_ports_rejected(self):
        with self.assertRaises(ValueError):
            build_plist(self.python,self.source,self.core,self.token,self.state/"log",47821,47821)
    def test_existing_symlink_rejected(self):
        (self.state/"gateway.py").symlink_to(self.source)
        with self.assertRaises(FileExistsError): self.install()
        self.assertEqual(self.source.read_text(),"# gateway")
    def test_invalid_token_rejected(self):
        self.token.write_text("not a token")
        with self.assertRaises(ValueError): self.install()

    def test_tls_arguments(self):
        cert=self.state/"cert.pem"
        key=self.state/"key.pem"
        p=prepare(self.home,self.python,self.source,self.core,tls_cert=cert,tls_key=key)
        args=plistlib.loads(p.read_bytes())["ProgramArguments"]
        self.assertEqual(args[-4:],["--tls-cert",str(cert),"--tls-key",str(key)])
    def test_partial_tls_config_rejected(self):
        with self.assertRaises(ValueError):
            build_plist(self.python,self.source,self.core,self.token,self.state/"log",tls_cert=self.state/"cert")
