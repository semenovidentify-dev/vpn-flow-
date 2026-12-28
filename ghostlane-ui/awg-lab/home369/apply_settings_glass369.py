#!/usr/bin/env python3
"""Root settings opens horizontally; static frosted artwork, no live backdrop blur."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);here=Path(__file__).parent
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a));s=s.replace(a,b,1)
edit('// Fraction hidden: 1 = below viewport, 0 = full-screen.','// Fraction hidden: 1 = right of viewport, 0 = full-screen.')
# Remove legacy unused vertical/shared-title state; settings content keeps its
# callback ABI for nested navigators, but no gesture closes it.
a=s.index('    val settingsDismissFromContent =');b=s.index('    var appSettingsInitialRoute',a)
s=s[:a]+'''    val settingsHapticView = LocalView.current
    var reserveOpen341 by remember { mutableStateOf(false) }
'''+s[b:]
edit('    val canCloseSettings by rememberUpdatedState(isAppSettingsOpen && !settingsMoving)\n','')
edit('            sharedSettingsTitleVisible = true\n','')
a=s.index('    // Owner prefers a more visible blur.');b=s.index('        awaitEachGesture {',a)
s=s[:a]+'''    // The settings layer owns a pre-blurred bitmap. No render effect on Home.
    Box(Modifier.fillMaxSize().pointerInput(Unit) {
'''+s[b:]
a=s.index('            val opening = canOpenSettings');b=s.index('            var dragging = false',a)
s=s[:a]+'''            val opening = canOpenSettings
            val viewport = size.width.toFloat().coerceAtLeast(1f)
            if(!SettingsOpenGesture369.eligible(opening, down.position.x, down.position.y,
                    viewport,size.height.toFloat(),24.dp.toPx(),112.dp.toPx(),180.dp.toPx()))
                return@awaitEachGesture
            // Give the child at this down event its normal Main pass. A CTA,
            // gear, or another consuming interactive target is never stolen.
            if(awaitPointerEvent(PointerEventPass.Main).changes.any{it.isConsumed})
                return@awaitEachGesture
'''+s[b:]
edit('            var velocityY = 0f','            var velocityX = 0f')
edit('            var fraction = if (opening) 1f else 0f','            var fraction = 1f')
edit('                            velocityY = tracker.calculateVelocity().y','                            velocityX = tracker.calculateVelocity().x')
a=s.index('                        if (abs(dx) > slop');b=s.index('                    change.consume()',a)
s=s[:a]+'''                        when(SettingsOpenGesture369.intention(dx,dy,slop)) {
                            SettingsOpenGesture369.Intent.Reject->break
                            SettingsOpenGesture369.Intent.Wait->continue
                            SettingsOpenGesture369.Intent.Open->Unit
                        }
                        dragging = true
                        beginPull(true)
                        fraction = (fraction + (dx + slop) / viewport).coerceIn(0f, 1f)
                    } else {
                        fraction = (fraction + delta.x / viewport).coerceIn(0f, 1f)
                    }
'''+s[b:]
edit('                    settingsFraction.floatValue = if (opening) 1f - progress * (0.78f + 0.22f * progress) else fraction','                    settingsFraction.floatValue = 1f - progress * (0.78f + 0.22f * progress)')
edit('                            progress, -dy / 1.dp.toPx(), 0f, false)) {','                            progress, -dx / 1.dp.toPx(), 0f, false)) {')
edit('                    val progress = if (opening) 1f - fraction else fraction','                    val progress = 1f - fraction')
edit('                        travelDp = (dy * direction) / 1.dp.toPx(),\n                        velocityDp = (velocityY * direction) / 1.dp.toPx(),','                        travelDp = -dx / 1.dp.toPx(),\n                        velocityDp = -velocityX / 1.dp.toPx(),')
edit('                    finishPull(if (commit) opening else !opening, if (cancelled) 0f else velocityY / viewport, opening && commit && !hapticSent)','                    finishPull(commit, if (cancelled) 0f else velocityX / viewport, commit && !hapticSent)')
a=s.index('    val glassBackdrop = false');b=s.index('    ) {',a)
s=s[:a]+'''    if (!isAppSettingsOpen || settingsMoving) {
    Box(
        Modifier.fillMaxSize()
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)
'''+s[b:]
edit('            translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)','            translationX = size.width * settingsFraction.floatValue.coerceIn(0f,1f)')
edit('''            onDismissGesturePriorityChanged = { settingsDismissFromContent.value = it },
            onSharedTitleVisibilityChanged = { sharedSettingsTitleVisible = it },
            glassBackdrop = glassBackdrop,
''','')
for imp in ['androidx.compose.foundation.layout.WindowInsets','androidx.compose.ui.layout.onSizeChanged','androidx.compose.ui.platform.LocalDensity','androidx.compose.ui.graphics.RenderEffect','androidx.compose.ui.graphics.BlurEffect','androidx.compose.runtime.derivedStateOf','androidx.compose.ui.draw.drawWithContent']:
 s=s.replace('import '+imp+'\n','')
p.write_text(s)
q=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/SettingsOpenGesture369.kt';q.write_bytes((here/q.name).read_bytes())
p=p.with_name('AndroidAppSettingsSheets.kt');s=p.read_text()
edit('import multiplatform_app.sharedui.generated.resources.Res\n','import multiplatform_app.sharedui.generated.resources.Res\nimport multiplatform_app.sharedui.generated.resources.obhodus_settings_frost_369\n')
edit('''    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background
    ) {
        Column(''','''    val original=MaterialTheme.colorScheme
    val dark=original.background.luminance()<.5f
    val tint=if(dark)Color(0xFF101E29).copy(alpha=.76f) else Color(0xFFEDF2F5).copy(alpha=.68f)
    val glass=original.copy(
        background=original.background.copy(alpha=.62f),
        surface=original.surface.copy(alpha=.84f),
        surfaceContainerLowest=original.surfaceContainerLowest.copy(alpha=.74f),
        surfaceContainerLow=original.surfaceContainerLow.copy(alpha=.72f),
        surfaceContainer=original.surfaceContainer.copy(alpha=.76f),
        surfaceContainerHigh=original.surfaceContainerHigh.copy(alpha=.80f),
        surfaceContainerHighest=original.surfaceContainerHighest.copy(alpha=.85f))
    Box(Modifier.fillMaxSize()) {
        Image(painterResource(Res.drawable.obhodus_settings_frost_369),null,
            modifier=Modifier.matchParentSize(),contentScale=ContentScale.Crop)
        Box(Modifier.matchParentSize().background(tint))
        MaterialTheme(colorScheme=glass) {
        Column(''')
edit('''        }
    }
}

internal enum class AppSettingsInitialRoute''','''        }
        }
    }
}

internal enum class AppSettingsInitialRoute''')
p.write_text(s)
assets=root/'sharedUI/src/commonMain/composeResources/drawable'
(assets/'obhodus_settings_frost_369.jpg').write_bytes((here/'obhodus_settings_frost_369.jpg').read_bytes())
print('SETTINGS_GLASS_369_HORIZONTAL_ONLY_STATIC_FROST_APPLIED')
