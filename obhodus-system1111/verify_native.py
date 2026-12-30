"""Verify the entire ABI against authenticated RC8 and the approved 1.1.11 LTE build."""
from pathlib import Path
import hashlib,sys,zipfile,json

abi,apk,*produced=sys.argv[1:]
assert abi=='arm64-v8a' and len(produced)==1
sha=lambda b:hashlib.sha256(b).hexdigest()
here=Path('ghostlane-ui/awg-lab/rc37')
app=Path('upstream/androidApp')
with zipfile.ZipFile(apk) as z:
    pins=json.loads((here/'native.json').read_text())[abi]
    def inventory(archive):
        return {n:sha(archive.read(n)) for n in archive.namelist() if n.startswith('lib/') and n.endswith('.so')}
    assert inventory(z)==pins
    if produced:
        with zipfile.ZipFile(produced[0]) as out:
            key='lib/arm64-v8a/libghostlane_core.so'
            assert len(pins)==10 and pins[key]=='ee1b0f6fb0a6f0b08439f9cd70f5d4fb55f615a315ec364b6723909a3888df55'
            assert inventory(out)=={**pins,key:'0baecffaf567c5b10f68ea5019bbeaa2c501fe8687c6ba133cdb738a96b64a4c'}, inventory(out)
            assert all(out.namelist().count(n)==1 for n in pins)
            if abi=='arm64-v8a':
                assert z.read('assets/third_party/verified-awg-pins.json')==out.read('assets/third_party/verified-awg-pins.json')
        print('RC37_PACKAGED_9_EXACT_AND_RTC1111_PINNED',abi,len(pins))
