import tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
from sf.config import Secrets, telegram_api, validate_telegram_api

class ApiPairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sec=Secrets(Path(self.tmp.name))
        env=patch.dict(os.environ,{},clear=True)
        env.start()
        self.addCleanup(env.stop)
    def test_bounds(self):
        for i in ("0","-1","2147483648","1.5","true","1_000",None):
            with self.assertRaises(ValueError):validate_telegram_api(i,"a"*32)
        self.assertEqual(validate_telegram_api("2147483647","A"*32),(2147483647,"a"*32))
    def test_invalid_hash(self):
        with self.assertRaises(ValueError):validate_telegram_api(1,"z"*32)
    def test_pair_persisted_together(self):
        self.sec.set("web_token","test")
        self.sec.set_tg_api(123,"B"*32)
        other=Secrets(Path(self.tmp.name))
        self.assertEqual(telegram_api(other),(123,"b"*32))
        self.assertEqual(other.get("web_token"),"test")
        self.assertEqual(other.path.stat().st_mode & 0o777,0o600)
    def test_failed_write_preserves_previous_pair(self):
        self.sec.set_tg_api(123,"a"*32)
        before=self.sec.path.read_bytes()
        with patch("sf.config._atomic_write",side_effect=OSError("test")):
            with self.assertRaises(OSError):self.sec.set_tg_api(124,"b"*32)
        self.assertEqual(telegram_api(self.sec),(123,"a"*32))
        self.assertEqual(self.sec.path.read_bytes(),before)
    def test_invalid_saved_pair_returns_setup_without_deleting(self):
        self.sec.set("tg_api_id","invalid")
        self.sec.set("tg_api_hash","a"*32)
        before=self.sec.path.read_bytes()
        self.assertIsNone(telegram_api(self.sec))
        self.assertEqual(self.sec.path.read_bytes(),before)
    def test_partial_environment_rejected(self):
        self.sec.set_tg_api(123,"a"*32)
        os.environ["SALESFLOW_TG_API_ID"]="99"
        with self.assertRaises(ValueError):telegram_api(self.sec)
