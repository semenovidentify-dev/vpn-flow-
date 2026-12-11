import hashlib, tempfile, unittest, zipfile
from pathlib import Path
from package_gateway import FILES, NAME, package

class PackageTests(unittest.TestCase):
    def test_only_allowlist_and_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/"source";source.mkdir()
            for name in FILES:(source/name).write_text(name)
            (source/"secrets.json").write_text("PRIVATE")
            out=root/"dist"; target=package(source,out)
            with zipfile.ZipFile(target) as z:
                self.assertEqual(z.namelist(),["SalesFlow-ServerLab-Gateway/"+x for x in FILES])
                self.assertFalse(any(b"PRIVATE" in z.read(n) for n in z.namelist()))
            self.assertEqual((out/(NAME+".sha256")).read_text().split()[0],hashlib.sha256(target.read_bytes()).hexdigest())
