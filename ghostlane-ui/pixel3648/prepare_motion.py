#!/usr/bin/env python3
"""348 scoped feedback/motion. Keep visual blur and existing navigation/drag policy.
No native, VPN, accounts, routing or seasonal launcher changes."""
from pathlib import Path
import sys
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
part=one(part,"stiffness = 1600f,","stiffness = SettingsBackdropMotion348.STIFFNESS,")
assert "Spring.DampingRatioNoBouncy" in part and "visibilityThreshold = 0.005f" in part and "releaseVelocity.coerceIn(-4f, 4f)" in part
s=s[:a]+part+s[b:]
a=s.index("    // Cache small blur-radius steps rather than allocating an effect on every frame.")
b=s.index("\n    Box(Modifier.fillMaxSize().pointerInput(Unit)",a)
old=s[a:b]
assert "val blurSteps" in old and "BlurEffect(radius, radius)" in old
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
s=one(s,'''                val step = ((1f - settingsFraction.floatValue) * 4f + 0.5f).toInt().coerceIn(0, 4)
                renderEffect = blurSteps[step]''','''                renderEffect = blurSteps[blurStep348.value]''')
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
