import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from preflight_319_app import METHODS, CLASS, verify_reports


class GateTest(unittest.TestCase):
    def test_report_identities(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'TEST-319.xml'
            root = ET.Element('testsuite')
            for name in METHODS:
                ET.SubElement(root, 'testcase', classname=CLASS, name=name + '()[jvm]')

            def write():
                ET.ElementTree(root).write(p)

            def reject():
                write()
                with self.assertRaises(ValueError):
                    verify_reports(p.parent)

            write()
            verify_reports(p.parent)
            root[0].set('classname', 'wrong.Class')
            reject()
            root[0].set('classname', CLASS)
            root[0].set('name', METHODS[0] + '(foreign)')
            reject()
            root[0].set('name', METHODS[0])
            for tag in ('failure', 'error', 'skipped'):
                child = ET.SubElement(root[0], tag)
                reject()
                root[0].remove(child)
            duplicate = ET.SubElement(root, 'testcase', classname=CLASS, name=METHODS[0])
            reject()
            root.remove(duplicate)
            root.remove(root[0])
            reject()


if __name__ == '__main__':
    unittest.main()
