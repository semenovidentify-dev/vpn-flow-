import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from verify_regressions import REQUIRED, verify_reports


class RegressionVerifierTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.root = ET.Element('testsuite')
        for cls, name in sorted(REQUIRED):
            ET.SubElement(self.root, 'testcase', classname=cls, name=name)

    def write(self, name='TEST-regressions.xml'):
        ET.ElementTree(self.root).write(self.directory / name)

    def test_exact_identities_and_jvm_suffix(self):
        self.root[0].set('name', self.root[0].get('name') + '()[jvm]')
        self.root[1].set('name', self.root[1].get('name') + '[jvm]')
        self.write()
        self.assertEqual(verify_reports(self.directory), REQUIRED)

    def test_wrong_class_cannot_satisfy_gate(self):
        self.root[0].set('classname', 'other.Test')
        self.write()
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            verify_reports(self.directory)

    def test_missing_class(self):
        del self.root[0].attrib['classname']
        self.write()
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            verify_reports(self.directory)

    def test_duplicate_identity(self):
        self.write()
        self.write('TEST-duplicate.xml')
        with self.assertRaisesRegex(ValueError, 'Duplicate required'):
            verify_reports(self.directory)

    def test_failure_error_skip(self):
        for tag in ('failure', 'error', 'skipped'):
            with self.subTest(tag=tag):
                child = ET.SubElement(self.root[0], tag)
                self.write()
                with self.assertRaisesRegex(ValueError, 'did not pass'):
                    verify_reports(self.directory)
                self.root[0].remove(child)

    def test_missing_method(self):
        self.root.remove(self.root[0])
        self.write()
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            verify_reports(self.directory)

    def test_arbitrary_suffix_is_not_a_test_identity(self):
        self.root[0].set('name', self.root[0].get('name') + '(unrelated)')
        self.write()
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            verify_reports(self.directory)

    def test_no_reports(self):
        with self.assertRaisesRegex(ValueError, 'No JVM test reports'):
            verify_reports(self.directory)

    def test_malformed_report(self):
        self.write()
        (self.directory / 'TEST-broken.xml').write_text('<testsuite>')
        with self.assertRaises(ET.ParseError):
            verify_reports(self.directory)


if __name__ == '__main__':
    unittest.main()
