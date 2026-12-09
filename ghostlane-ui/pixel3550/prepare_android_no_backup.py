#!/usr/bin/env python3
"""311 source-only: explicit no-backup and device-transfer exclusions."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root = Path(sys.argv[1])
p = root / "androidApp/src/main/AndroidManifest.xml"
s = p.read_text()
old = '        android:allowBackup="false"\n'
new = old + '        android:fullBackupContent="@xml/obhodus_no_backup"\n        android:dataExtractionRules="@xml/obhodus_no_transfer"\n'
if s.count(old) != 1 or "android:dataExtractionRules=" in s or "android:fullBackupContent=" in s:
    raise SystemExit("Unexpected manifest backup policy")
s = s.replace(old, new, 1)
ET.fromstring(s)
domains = ["root", "file", "database", "sharedpref", "external",
           "device_root", "device_file", "device_database", "device_sharedpref"]
def rules(indent):
    return "".join(indent + '<exclude domain="' + d + '" path="." />\n' for d in domains)
legacy = '<?xml version="1.0" encoding="utf-8"?>\n<full-backup-content>\n' + rules("    ") + '</full-backup-content>\n'
modern = '<?xml version="1.0" encoding="utf-8"?>\n<data-extraction-rules>\n    <cloud-backup>\n' + rules("        ") + '    </cloud-backup>\n    <device-transfer>\n' + rules("        ") + '    </device-transfer>\n</data-extraction-rules>\n'
files = {"obhodus_no_backup.xml": legacy, "obhodus_no_transfer.xml": modern}
for name, data in files.items():
    f = p.parent / "res/xml" / name
    if f.exists():
        raise SystemExit("Backup rule already exists: " + name)
    parsed = ET.fromstring(data)
    sections = [parsed] if parsed.tag == "full-backup-content" else list(parsed)
    for section in sections:
        assert {e.attrib["domain"] for e in section} == set(domains)
        assert all(e.tag == "exclude" and e.attrib["path"] == "." for e in section)
for name, data in files.items():
    (p.parent / "res/xml" / name).write_text(data)
p.write_text(s)
print("OBHODUS_NO_BACKUP_SOURCE PASS")
