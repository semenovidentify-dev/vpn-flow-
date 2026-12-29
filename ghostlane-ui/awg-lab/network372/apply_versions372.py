#!/usr/bin/env python3
"""Installed-version labels only, after final .11 presentation and AWG pin generation."""
from pathlib import Path
import sys
here=Path(__file__).parent.resolve()
root=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
p=root/'AndroidAppSettingsSheets.kt';old=p.read_text();s=old

def one(a,b,expected=1):
 global s
 assert s.count(a)==expected,(a[:100],s.count(a));s=s.replace(a,b)

old_panel='''stringResource(Res.string.obhodus_pdf_version) + " " + CurrentAppInfo.value.version.removePrefix("v")'''
real=old_panel+''' +\n                        " · AWG " + org.olcbox.app.awgupdate.AwgEnginePinRc.TAG.removePrefix("v")'''
# The production .11 contains the generated wrapper pin, partial UI sources
# may contain only the app version. Both are explicitly supported; no broad regex.
if s.count(real)==1:one(real,'rememberInstalledVersions372().panelLabel')
else:one(old_panel,'rememberInstalledVersions372().panelLabel')
one('''"Обходус · v" + CurrentAppInfo.value.version.removePrefix("v")''','rememberInstalledVersions372().appLabel',2)
one('''stringResource(Res.string.updates_current_version, CurrentAppInfo.value.version)''','''stringResource(Res.string.updates_current_version, rememberInstalledVersions372().appVersionText)''')
# Remove now unused import only when no other uses remain.
if s.count('CurrentAppInfo')==1:one('import org.olcbox.app.CurrentAppInfo\n','')
assert s.count('rememberInstalledVersions372().panelLabel')==1 and s.count('rememberInstalledVersions372().appLabel')==2
assert 'CurrentAppInfo.value.version' not in s
# Do not alter the actual management panel click target or existing settings actions.
assert s.count('https://flow-core.duckdns.org/')==old.count('https://flow-core.duckdns.org/')
for name in ['InstalledVersions372.kt','VersionDisplay372.kt']:
 assert not (root/name).exists(),name
(root/'InstalledVersions372.kt').write_bytes((here/'InstalledVersions372.kt').read_bytes())
(root/'VersionDisplay372.kt').write_bytes((here/'VersionDisplay372.kt').read_bytes())
p.write_text(s)
print('INSTALLED_VERSIONS_372_PACKAGE_INFO_AND_PACKAGED_AWG_GO_PIN_VERIFIED_SOURCE_ONLY')
