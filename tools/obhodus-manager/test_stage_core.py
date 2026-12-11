import hashlib
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import stage_core as sc
import manager as m

def elf(machine=62,marker=b'candidate'):
    b=bytearray(64)
    b[:7]=b'\x7fELF\x02\x01\x01'
    b[16:18]=(2).to_bytes(2,'little')
    b[18:20]=machine.to_bytes(2,'little')
    return bytes(b)+marker

class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.stage=self.root/'staging'
        self.stage.mkdir(mode=0o700)
        self.bin=self.root/'live'
        self.bin.write_bytes(elf(marker=b'live'))
        self.config=self.root/'config'
        self.config.write_text('private config')
        self.key=self.root/'keys'
        self.key.write_text('private keys')
        self.candidate=self.root/'candidate'
        self.candidate.write_bytes(elf())
        self.old=sc.sha256_file(self.bin)
        (self.root/'attached').write_text(self.old)
        self.ident={'pid':'123','invocation':'a'*32}
        for name,value in [('BIN',self.bin),('CONFIG',self.config),('STATE',self.root),('RING',self.key)]:
            p=patch.object(m,name,value)
            p.start()
            self.addCleanup(p.stop)
        for name,value in [('ready',True),('confirmed',True),('identity',self.ident),('read_stats',{'link':'up'})]:
            p=patch.object(m,name,return_value=value)
            p.start()
            self.addCleanup(p.stop)
        p=patch.object(sc.platform,'machine',return_value='x86_64')
        p.start()
        self.addCleanup(p.stop)
    def run_stage(self,sha=None):
        return sc.stage(self.candidate,sha or sc.sha256_file(self.candidate),'f'*40,self.stage)
    def test_stage_does_not_change_live_files(self):
        with patch.object(m,'cmd') as cmd:
            dest=self.run_stage()
            cmd.assert_not_called()
        self.assertEqual(sc.sha256_file(dest/'previous'),self.old)
        self.assertEqual(sc.sha256_file(dest/'candidate'),sc.sha256_file(self.candidate))
        self.assertEqual(sc.sha256_file(self.bin),self.old)
        self.assertEqual(self.key.read_text(),'private keys')
        self.assertEqual(self.config.read_text(),'private config')
        self.assertNotIn('private keys',(dest/'manifest.json').read_text())
        self.assertEqual({p.name for p in dest.iterdir()},{'candidate','previous','manifest.json'})
    def test_bad_checksum_removes_staging(self):
        with self.assertRaises(ValueError): self.run_stage('1'*64)
        self.assertEqual(list(self.stage.iterdir()),[])
    def test_wrong_architecture(self):
        self.candidate.write_bytes(elf(183))
        with self.assertRaises(ValueError): self.run_stage()
    def test_unhealthy_carrier(self):
        m.read_stats.return_value={'link':'down'}
        with self.assertRaises(ValueError): self.run_stage()
    def test_unconfirmed_ring(self):
        m.confirmed.return_value=False
        with self.assertRaises(ValueError): self.run_stage()
    def test_symlink_candidate(self):
        self.candidate.unlink()
        self.candidate.symlink_to(self.bin)
        with self.assertRaises(ValueError): sc.validate_elf(self.candidate,'x86_64')
    def test_changed_process_aborts(self):
        m.identity.side_effect=[self.ident,{'pid':'124','invocation':'b'*32}]
        with self.assertRaises(ValueError): self.run_stage()
        self.assertEqual(list(self.stage.iterdir()),[])

if __name__=='__main__': unittest.main()
