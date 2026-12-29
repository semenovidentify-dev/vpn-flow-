#!/usr/bin/env python3
"""Narrow overlay over exact RC2 effective source; the home layer is unchanged."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
p=a/'AndroidMainScreen.kt';version=a/'VersionDisplay372.kt'
before={str(x.relative_to(root)):sha(x) for x in (p,version)}
s=p.read_text()
old='''            val motion=org.olcbox.app.ui.features.home.settingsFeather372(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            translationX=motion.translationPx
            alpha=motion.sheetAlpha
            clip=true
            // Only a moving layer is composited for the leading-edge alpha mask.
            compositingStrategy=if(motion.featherPx>0.1f) CompositingStrategy.Offscreen else CompositingStrategy.Auto
            renderEffect=null'''
new='''            val motion=org.olcbox.app.ui.features.home.settingsContent373(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
            translationX=motion.translationPx
            alpha=motion.sheetAlpha
            clip=true
            // AppSettingsSheet (header, icons, rows and panels) is the single
            // incoming layer. Keep its edge mask within that same moving layer.
            compositingStrategy=if(motion.featherPx>0.1f) CompositingStrategy.Offscreen else CompositingStrategy.Auto
            renderEffect=if(motion.contentBlurPx>0.1f)
                androidx.compose.ui.graphics.BlurEffect(motion.contentBlurPx,motion.contentBlurPx,
                    androidx.compose.ui.graphics.TileMode.Clamp) else null'''
s=swap(s,old,new)
s=swap(s,'// DstIn is confined to the leading 22dp strip; neither text nor whole resting sheet is blurred.',
           '// DstIn softens only the moving leading edge; content blur is applied once above.')
p.write_text(s)
version.write_text(swap(version.read_text(),'major?.let{"Релиз-кандидат $it"}','major?.let{"$it RC"}'))
added=c/'SettingsContent373.kt'
assert not added.exists()
shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,version,added)}
receipt={'base':'3d7b0476388a1fe8fe31e33f0b200f770d81bc3c','before':before,'after':after,'version':'37.0.0-rc.3','versionCode':101003}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC3_SETTINGS_CONTENT_EXACT_ANCHORS_APPLIED')
