import json, os, socket, tempfile, unittest
from pathlib import Path
from gateway import upstream_private

class PrivateIPCTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name)
        self.secret=self.home/"secrets.json"
        self.secret.write_text(json.dumps({"web_token":"a"*43}))
        self.secret.chmod(0o600)
        self.ipc=self.home/"remote.sock"
    def test_missing_socket_fails_closed(self):
        with self.assertRaises(FileNotFoundError):
            upstream_private(self.home,47824,"/api/state")
    def test_regular_file_rejected(self):
        self.ipc.write_text("not a socket")
        with self.assertRaises(ValueError):
            upstream_private(self.home,47824,"/api/state")
    def test_symlink_rejected(self):
        self.ipc.symlink_to(self.secret)
        with self.assertRaises(ValueError):
            upstream_private(self.home,47824,"/api/state")
    def test_nonprivate_directory_rejected(self):
        self.home.chmod(0o755)
        with self.assertRaises(ValueError):
            upstream_private(self.home,47824,"/api/state")
    def test_nonprivate_socket_rejected(self):
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(str(self.ipc))
            self.ipc.chmod(0o666)
            with self.assertRaises(ValueError):
                upstream_private(self.home,47824,"/api/state")
    def test_unsafe_secret_and_path_rejected(self):
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(str(self.ipc))
            self.ipc.chmod(0o600)
            self.secret.chmod(0o644)
            with self.assertRaises(ValueError):
                upstream_private(self.home,47824,"/api/state")
            self.secret.chmod(0o600)
            with self.assertRaises(ValueError):
                upstream_private(self.home,47824,"/api/settings")
