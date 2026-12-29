#!/usr/bin/env python3
"""Apply after rc37/restore.py, before the ephemeral x86 capture fixture."""
from pathlib import Path
import hashlib,json,shutil,sys,subprocess
D=Path(__file__).resolve().parent; root=Path(sys.argv[1]).resolve(); rel=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
receipt=json.loads((D/'source-receipt.json').read_text())
for name,expected in receipt['before'].items(): assert sha(root/rel/name)==expected,(name,sha(root/rel/name))
for name in receipt['before']:
 shutil.copyfile(D/'next'/rel/name,root/rel/name)
for name in receipt['added']:
 assert not (root/rel/name).exists(),name
 shutil.copyfile(D/'next'/rel/name,root/rel/name)
for name,expected in (receipt['after']|receipt['added']).items(): assert sha(root/rel/name)==expected,name
res=root/'sharedUI/src/commonMain/composeResources/drawable'
assert res.is_dir(),res
for name,spec in json.loads((D/'asset-receipt.json').read_text())['assets'].items():
 p=D/'assets'/name;assert sha(p)==spec['sha256'];shutil.copyfile(p,res/name);assert sha(res/name)==spec['sha256']
print('RC2_HOME_FULL_BLEED_CONTINUOUS_SEAMLESS_GLASS_SOURCE_PASS')
