#!/usr/bin/env python3
"""Late overlay to preserve Work's exact RC1 restore and the final outlined updater button."""
from pathlib import Path
import hashlib,shutil,subprocess,sys
D=Path(__file__).parent.resolve()
root=Path(sys.argv[1]).resolve()
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
bases={
'AwgUpdateContract.kt':'df7f4a8efea9788a9a1b5d641a0f11be36d460d32141ae58b999b8d1fdcf6e76',
'AwgUpdateClientRc.kt':'919d5b53df978554fc182614ff9a82dd0864c0dd40ed5a119b79ef8947d223dc'}
for n,h in bases.items():
 p=a/'awgupdate'/n
 assert sha(p)==h,(n,sha(p))
s=a/'ui/activities/AwgUpdateSectionRc.kt';before=s.read_text()
assert 'OutlinedButton(onClick={' in before and 'expires_in=365' in before, 'RC1 outlined updater/PAT prefill missing'
raw=(D/'rc2-update-diagnostics.patch').read_text()
section_path='ghostlane-ui/awg-lab/update/AwgUpdateSectionRc.kt'
marker='diff --git a/'+section_path+' b/'+section_path
assert raw.count(marker)==1
rel='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AwgUpdateSectionRc.kt'
patch=raw[raw.index(marker):].replace(section_path,rel)
for args in (['--dry-run'],[]):
 subprocess.run(['patch','--batch','--forward','--fuzz=0','-p1',*args],cwd=root,input=patch.encode(),check=True)
for n in bases:shutil.copyfile(D/'next'/n,a/'awgupdate'/n)
after=s.read_text()
for old in ('OutlinedButton(onClick={','expires_in=365','client.savePrivateReadToken(value)','client.verifyForInstall(apk)','client.installIntent(apk)'):
 assert before.count(old)==after.count(old)>0,old
assert 'AwgUpdateContract.OlderCatalog' in after and 'Установлена более новая версия' in after
print('RC2_EXACT_UPDATER_DIAGNOSTICS_OVERLAY_PASS')
