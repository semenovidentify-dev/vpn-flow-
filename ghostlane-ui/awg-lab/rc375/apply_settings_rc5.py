#!/usr/bin/env python3
"""RC5: keep the RC4 stationary material; replace its separately timed gates."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new,n=1):
 assert s.count(old)==n,(old[:90],s.count(old))
 return s.replace(old,new)
p=a/'AndroidMainScreen.kt';home=c/'HomeScreenContent.kt'
before={str(x.relative_to(root)):sha(x) for x in (p,home)}
s=p.read_text()
s=swap(s,'org.olcbox.app.ui.features.home.settingsBackdrop374(', 'org.olcbox.app.ui.features.home.settingsBackdrop375(',3)
s=swap(s,'renderEffect=if(motion.contentBlurPx>0.1f)','renderEffect=if(motion.contentBlurPx>0f)')
s=swap(s,'if (abs(target - start) > 0.001f) {','if (!settingsReducedMotion372 && abs(target - start) > 0.001f) {')
s=swap(s,'durationMillis = (180 + 200 * abs(target-start)).toInt(),','durationMillis = org.olcbox.app.ui.features.home.settingsSettleDuration375(target-start),')
p.write_text(s)
s=home.read_text()
s=swap(s,'{ settingsBackdrop374(1f,false,0f,1f,false,false) }','{ settingsBackdrop375(1f,false,0f,1f,false,false) }')
s=swap(s,'renderEffect=if(motion.artBlurPx>0.1f)','renderEffect=if(motion.artBlurPx>0f)')
home.write_text(s)
added=c/'SettingsBackdrop375.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,home,added)}
receipt={'base':'b5555af43958c4d7fa797e798f25a939975bd118','before':before,'after':after,'version':'37.0.0-rc.5','versionCode':101005}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC5_SHARED_PROGRESS_EXACT_ANCHORS_APPLIED')
