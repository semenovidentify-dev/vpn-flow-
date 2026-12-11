import hashlib
import pathlib
import tempfile
import unittest
import zipfile

import import_core_candidate as ic

class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.dest=self.root/'dest'
        self.dest.mkdir()
        self.archive=self.root/'test.zip'
        self.binary=b'fixture binary'
        self.entries={name:b'fixture' for name in ic.EXPECTED}
        self.entries.update({'olcrtc':self.binary,'SHA256SUMS':(hashlib.sha256(self.binary).hexdigest()+'  olcrtc\n').encode(),'manager-revision.txt':ic.MANAGER_REV.encode(),'upstream-revision.txt':ic.UPSTREAM_REV.encode()})
    def make_archive(self):
        with zipfile.ZipFile(self.archive,'w') as z:
            for name,data in self.entries.items(): z.writestr(name,data)
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()
    def test_verified_candidate(self):
        candidate,sha=ic.extract_verified(self.archive,self.dest,self.make_archive())
        self.assertEqual(candidate.read_bytes(),self.binary)
        self.assertEqual(sha,hashlib.sha256(self.binary).hexdigest())
    def test_bad_archive_digest(self):
        self.make_archive()
        with self.assertRaises(ValueError): ic.extract_verified(self.archive,self.dest,'0'*64)
    def test_bad_binary_digest(self):
        self.entries['olcrtc']=b'changed binary'
        with self.assertRaises(ValueError): ic.extract_verified(self.archive,self.dest,self.make_archive())
    def test_wrong_revision(self):
        self.entries['manager-revision.txt']=b'wrong revision'
        with self.assertRaises(ValueError): ic.extract_verified(self.archive,self.dest,self.make_archive())
    def test_extra_path(self):
        self.entries['../../escape']=b'bad'
        with self.assertRaises(ValueError): ic.extract_verified(self.archive,self.dest,self.make_archive())
        self.assertFalse((self.root.parent/'escape').exists())
    def test_duplicate_entry(self):
        self.make_archive()
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(self.archive,'a') as z: z.writestr('olcrtc',b'bad')
        sha=hashlib.sha256(self.archive.read_bytes()).hexdigest()
        with self.assertRaises(ValueError): ic.extract_verified(self.archive,self.dest,sha)

if __name__=='__main__': unittest.main()
