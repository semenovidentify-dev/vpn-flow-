#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
s=(root/'AndroidAppSettingsSheets.kt').read_text();i=(root/'InstalledVersions372.kt').read_text();p=(root/'VersionDisplay372.kt').read_text()
checks={
 'panel reads installed source':'rememberInstalledVersions372().panelLabel' in s,
 'footers installed label':s.count('rememberInstalledVersions372().appLabel')==2,
 'update current installed version':'rememberInstalledVersions372().appVersionText' in s,
 'no generated old AppInfo display':'CurrentAppInfo.value.version' not in s,
 'installed package actual version and build code':'getPackageInfo(app.packageName,0)' in i and 'info?.versionName,code' in i and 'it.longVersionCode' in i,
 'packaged verified pin with exact repo/module':'third_party/verified-awg-pins.json' in i and 'amnezia-vpn/amneziawg-go' in i and 'github.com/amnezia-vpn/amneziawg-go/v3' in i,
 'generated official pins agree':'AwgEnginePinRc.GO_TAG,AwgEnginePinRc.GO_COMMIT,AwgEnginePinRc.GO_SUM' in i and 'generated==it' in p,
 'actual bundled AWG native entry, ABI splits':'sourceDir' in i and 'splitSourceDirs' in i and 'lib/$abi/libobhodus_awg_lab.so' in i,
 'actual engine Go tag not Android wrapper':'?.goTag' in p and '?.androidTag' not in p,
 'unknown honest fallback':'версия неизвестна' in p and 'packagedNative && generated==it && valid(it)' in p,
 'no cloud query/native runtime start':'URL(' not in i and 'System.loadLibrary' not in i and 'nativeStart' not in i,
 'no literal app or AWG version in reader/pure display':all(t not in i+p for t in ['36.0.12','100612','v3.1.20260814','ghostlane-core'])
}
for label,ok in checks.items(): assert ok,label;print('PASS',label)
print(f'INSTALLED_VERSIONS_372_SOURCE_GATES_PASS {len(checks)} compile=HOLD')
