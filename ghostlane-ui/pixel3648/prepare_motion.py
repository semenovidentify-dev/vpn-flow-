#!/usr/bin/env python3
"""348 scoped feedback/motion. Keep visual blur and existing navigation/drag policy.
No native, VPN, accounts, routing or seasonal launcher changes."""
from pathlib import Path
import sys,re
ROOT=Path(sys.argv[1]).resolve(); HERE=Path(__file__).parent
def one(s,a,b):
    assert s.count(a)==1,(a[:160],s.count(a))
    return s.replace(a,b,1)
def imp(s,name):
    line="import "+name+"\n"
    if line in s:return s
    at=s.index("\n",s.index("package "))+1
    return s[:at]+line+s[at:]
p=ROOT/"sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt"
s=p.read_text()
s=imp(s,"androidx.compose.foundation.interaction.collectIsPressedAsState")
s=one(s,'''                IconButton(onClick = callbacks.onSettingsClick, modifier = Modifier.size(56.dp)) {
                    Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint = MaterialTheme.colorScheme.onSurface, modifier = Modifier.size(24.dp))
                }''','''                val gearInteraction = remember { MutableInteractionSource() }
                val gearPressed = gearInteraction.collectIsPressedAsState()
                Box(Modifier.size(56.dp).clickable(
                    interactionSource = gearInteraction, indication = null,
                    role = androidx.compose.ui.semantics.Role.Button, onClick = callbacks.onSettingsClick),
                    contentAlignment = Alignment.Center) {
                    Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint = MaterialTheme.colorScheme.onSurface.copy(alpha = if (gearPressed.value) .75f else 1f),
                        modifier = Modifier.size(24.dp))
                }''')
p.write_text(s)
p=ROOT/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
s=p.read_text()
s=imp(s,"androidx.compose.runtime.derivedStateOf")
# Keep the existing no-bounce spring and travel/velocity/settle mechanics;
# avoid the abrupt 1600f settle and the four visible 1dp blur jumps.
a=s.index("fun settleSettings(open: Boolean")
b=s.index("\n    // V26:",a)
part=s[a:b]
# Prior release overlays may already have moderated the spring. Never
# accelerate a softer spring or change an unrelated tween/gesture policy.
matches=list(re.finditer(r"\bstiffness\s*=\s*([^,\n]+),",part))
assert len(matches)<=1
if matches:
    m=matches[0]
    prior=m.group(1).strip()
    print("OBHODUS_348_EFFECTIVE_PRIOR_STIFFNESS",prior)
    if re.fullmatch(r"[0-9.]+f",prior) and float(prior[:-1])>900:
        part=part[:m.start()]+"stiffness = SettingsBackdropMotion348.STIFFNESS,"+part[m.end():]
else:
    print("OBHODUS_348_EFFECTIVE_SETTLE_SPEC",part[:1800])
assert "settingsFraction.floatValue" in part and "settleSettings" in part
s=s[:a]+part+s[b:]
a=s.index("    // Cache small blur-radius steps rather than allocating an effect on every frame.")
b=s.index("\n    }",s.index("val blurSteps",a))+len("\n    }")
old=s[a:b]
assert "val blurSteps" in old and "BlurEffect(radius, radius)" in old
print("OBHODUS_348_EFFECTIVE_PRIOR_BLUR_CACHE",old[:700])
s=s[:a]+'''    // Nine immutable, cached effects. No per-frame RenderEffect construction.
    // The dashboard layer observes only the quantized step; sheet translation
    // remains smooth and independent, observing its original progress each frame.
    val blurDensity = androidx.compose.ui.platform.LocalDensity.current
    val blurSteps = remember(blurDensity) {
        List<RenderEffect?>(SettingsBackdropMotion348.MAX_STEP + 1) { step ->
            if (step == 0) null else {
                val radius = with(blurDensity) { (step * SettingsBackdropMotion348.STEP_DP).dp.toPx() }
                BlurEffect(radius, radius)
            }
        }
    }
    val blurStep348 = remember { derivedStateOf {
        SettingsBackdropMotion348.step(settingsFraction.floatValue)
    } }
'''+s[b:]
# Preserve current layer/clip and only replace the quantized step expression.
matches=list(re.finditer(r"(?m)^(\s*)val step = ([^\n]+)\n\s*renderEffect = blurSteps\[step\]",s))
assert len(matches)==1,[(m.group(0)[:200]) for m in matches]
m=matches[0]
print("OBHODUS_348_EFFECTIVE_PRIOR_BLUR_STEP",m.group(2))
s=s[:m.start()]+m.group(1)+"renderEffect = blurSteps[blurStep348.value]"+s[m.end():]
assert "SettingsMotionPolicy.shouldCommit" in s and "settingsDismissFromContent.value" in s
assert s.count("BlurEffect(radius, radius)")==1
p.write_text(s)
for rel,name in [
    ("sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/","SettingsBackdropMotion348.kt"),
    ("sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/activities/","SettingsBackdropMotion348Test.kt"),
]:
    out=ROOT/rel/name
    assert not out.exists(),str(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes((HERE/name).read_bytes())
print("OBHODUS_348_GEAR_AND_BACKDROP_MOTION_SOURCE PASS")
