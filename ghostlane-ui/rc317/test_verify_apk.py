import struct
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from verify_apk import CORE, check_elf, sha, verify_archive


def elf(align=16384, address=0, machine=183, extent=120, elf_type=3):
    data = bytearray(120)
    data[:6] = b'\x7fELF\x02\x01'
    struct.pack_into('<H', data, 16, elf_type)
    struct.pack_into('<H', data, 18, machine)
    struct.pack_into('<Q', data, 32, 64)
    struct.pack_into('<HH', data, 54, 56, 1)
    struct.pack_into('<IIQQQQQQ', data, 64, 1, 5, 0, address, 0, extent, extent, align)
    return bytes(data)


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'candidate.apk'
        self.core = elf()

    def archive(self, extra=(), compression=zipfile.ZIP_DEFLATED):
        with zipfile.ZipFile(self.path, 'w', compression=compression) as z:
            z.writestr('AndroidManifest.xml', b'manifest')
            z.writestr('classes.dex', b'dex')
            z.writestr(CORE, self.core)
            for name, value in extra:
                z.writestr(name, value)

    def verify(self):
        return verify_archive(self.path, sha(self.path.read_bytes()), sha(self.core))

    def test_valid(self):
        self.archive()
        self.assertEqual(self.verify(), (3, 1, 1, 1))

    def test_wrong_hash(self):
        self.archive()
        with self.assertRaisesRegex(ValueError, 'APK SHA256'):
            verify_archive(self.path, '0' * 64, sha(self.core))
        with self.assertRaisesRegex(ValueError, 'core SHA256'):
            verify_archive(self.path, sha(self.path.read_bytes()), '0' * 64)

    def test_wrong_abi(self):
        self.archive([('lib/x86_64/extra.so', self.core)])
        with self.assertRaisesRegex(ValueError, 'ABI'):
            self.verify()

    def test_duplicate(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            self.archive([(CORE, self.core)])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.verify()

    def test_unaligned_stored(self):
        self.archive(compression=zipfile.ZIP_STORED)
        with self.assertRaisesRegex(ValueError, 'unaligned stored'):
            self.verify()

    def test_bad_elf(self):
        for data, reason in [(elf(4096), 'alignment'), (elf(address=1), 'incongruent'),
                             (elf(machine=62), 'AArch64'), (elf(extent=121), 'extent'),
                             (self.core[:64], 'headers')]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                check_elf(data, 'test')

    def test_shared_object_type(self):
        for elf_type in (0, 1, 2, 4):
            with self.subTest(elf_type=elf_type), self.assertRaisesRegex(ValueError, 'ET_DYN'):
                check_elf(elf(elf_type=elf_type), 'test')

    def test_declared_alignment(self):
        self.assertEqual(check_elf(elf(align=65536, address=65536), 'test'), 1)
        with self.assertRaisesRegex(ValueError, 'incongruent'):
            check_elf(elf(align=65536, address=16384), 'test')

    def test_bad_crc(self):
        self.archive(compression=zipfile.ZIP_STORED)
        data = self.path.read_bytes().replace(b'manifest', b'manifesX', 1)
        self.path.write_bytes(data)
        with self.assertRaises((ValueError, zipfile.BadZipFile)):
            self.verify()


if __name__ == '__main__':
    unittest.main()
