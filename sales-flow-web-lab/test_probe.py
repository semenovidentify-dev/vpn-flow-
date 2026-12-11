import tempfile,unittest
from pathlib import Path
from probe import official_web_k,private_profile,detect_marker

class FakeLocator:
    def __init__(self):
        self.first=self
        self.waited=False
    def get_by_text(self,marker,exact):
        assert exact and marker.startswith("SFTEST-")
        return self
    async def wait_for(self,**kwargs):
        self.waited=True

class FakePage:
    url="https://web.telegram.org/k/#test"
    def __init__(self):self.item=FakeLocator()
    def locator(self,selector):
        assert selector=="#column-center"
        return self.item

class ProbeTests(unittest.IsolatedAsyncioTestCase):
    def test_origin(self):
        self.assertTrue(official_web_k("https://web.telegram.org/k/#test"))
        for u in ("http://web.telegram.org/k/","https://web.telegram.org.evil/k/",
                  "https://web.telegram.org/a/","https://user@web.telegram.org/k/",
                  "https://web.telegram.org/k/?x=1"):
            self.assertFalse(official_web_k(u))
    def test_private_profile(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"profile"
            private_profile(p)
            self.assertEqual(p.stat().st_mode&0o777,0o700)
            p.chmod(0o755)
            with self.assertRaises(ValueError):private_profile(p)
    async def test_exact_synthetic_marker(self):
        p=FakePage()
        self.assertGreaterEqual(await detect_marker(p,"SFTEST-"+"a"*24),0)
        self.assertTrue(p.item.waited)
    async def test_reject_arbitrary_text(self):
        p=FakePage()
        with self.assertRaises(ValueError):await detect_marker(p,"private message")
        self.assertFalse(p.item.waited)
    async def test_reject_other_origin(self):
        p=FakePage();p.url="https://example.com/k/"
        with self.assertRaises(ValueError):await detect_marker(p,"SFTEST-"+"b"*24)
        self.assertFalse(p.item.waited)
