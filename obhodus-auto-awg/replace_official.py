from pathlib import Path
import json,re,shutil,sys,hashlib
root=Path(sys.argv[1]);official=Path(sys.argv[2]);old=json.loads(Path(sys.argv[3]).read_text());new=json.loads(Path(sys.argv[4]).read_text());expect_tag=sys.argv[5];expect_commit=sys.argv[6]
def tag(x):assert re.fullmatch(r'v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,9}',x);return tuple(map(int,x[1:].split('.')))
assert new['android']['tag']==expect_tag and new['android']['commit']==expect_commit
assert tag(new['android']['tag'])>tag(old['android']['tag']) and tag(new['go']['tag'])>=tag(old['go']['tag'])
assert new['android']['repository']==old['android']['repository']=='amnezia-vpn/amneziawg-android'
assert new['go']['repository']==old['go']['repository']=='amnezia-vpn/amneziawg-go' and new['go']['module']==old['go']['module']=='github.com/amnezia-vpn/amneziawg-go/v3'
if new['go']['tag']==old['go']['tag']:assert new['go']==old['go']
dest=root/'androidApp/src/main/java/org/amnezia/awg';src=official/'tunnel/src/main/java/org/amnezia/awg'
for name in ('config','crypto'):
 assert (dest/name).is_dir() and (src/name).is_dir()
 # No links or external executable code copied; only official expected Java sources.
 assert all(x.is_dir() or (x.is_file() and not x.is_symlink() and x.suffix=='.java') for x in (src/name).rglob('*'))
 shutil.rmtree(dest/name);shutil.copytree(src/name,dest/name)
shutil.copyfile(src/'util/NonNullForAll.java',dest/'util/NonNullForAll.java')
pin=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/awgupdate/AwgEnginePinRc.kt'
def pintext(p):
 a=p['android'];g=p['go'];values={'TAG':a['tag'],'ANDROID_COMMIT':a['commit'],'GO_TAG':g['tag'],'GO_COMMIT':g['commit'],'GO_SUM':g['sum']}
 return 'package org.olcbox.app.awgupdate\ninternal object AwgEnginePinRc {\n'+''.join(f' const val {k}="{v}"\n' for k,v in values.items())+'}\n'
assert pin.read_text()==pintext(old);pin.write_text(pintext(new))
print('AUTO_OFFICIAL_NEW_PARSER_AND_INSTALLED_PIN_EXACT')
