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
a=s.index('    // Owner prefers a more visible blur.');b=s.index('    ) {',s.index('    val glassBackdrop = false',a))
s=s[:a]+'''    // The passive measured artwork owns the horizontal gesture. The root
    // only blocks new touches during a finite settle, and never opens settings.
    val artworkSwipe369=HomeSettingsSwipe369(
        enabled={canOpenSettings},begin={beginPull(true)},
        update={settingsFraction.floatValue=it},
        cue={settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)},
        finish={open,velocity,haptic->finishPull(open,velocity,haptic)})
    Box(Modifier.fillMaxSize().pointerInput(Unit) {
        awaitEachGesture {
            val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)
            if(!motionInProgress)return@awaitEachGesture
            down.consume()
            do {
                val event=awaitPointerEvent(PointerEventPass.Initial)
                event.changes.forEach{it.consume()}
            } while(event.changes.any{it.pressed})
        }
    }) {
    if (!isAppSettingsOpen || settingsMoving) {
    Box(
        Modifier.fillMaxSize()
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)
'''+s[b:]
edit('        org.olcbox.app.ui.features.home.LocalHomeRoutes362 provides routes362,',
    '        org.olcbox.app.ui.features.home.LocalHomeRoutes362 provides routes362,\n        LocalHomeSettingsSwipe369 provides artworkSwipe369,')
edit('            translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)','            translationX = size.width * settingsFraction.floatValue.coerceIn(0f,1f)')
edit('''            onDismissGesturePriorityChanged = { settingsDismissFromContent.value = it },
            onSharedTitleVisibilityChanged = { sharedSettingsTitleVisible = it },
            glassBackdrop = glassBackdrop,
''','')
for imp in ['androidx.compose.foundation.layout.WindowInsets','androidx.compose.ui.layout.onSizeChanged','androidx.compose.ui.platform.LocalDensity','androidx.compose.ui.graphics.RenderEffect','androidx.compose.ui.graphics.BlurEffect','androidx.compose.runtime.derivedStateOf','androidx.compose.ui.draw.drawWithContent','androidx.compose.ui.input.pointer.util.VelocityTracker']:
 s=s.replace('import '+imp+'\n','')
p.write_text(s)
q=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/SettingsOpenGesture369.kt';q.write_bytes((here/q.name).read_bytes())
q=q.with_name('HomeSettingsSwipe369.kt');q.write_bytes((here/q.name).read_bytes())
# Attach the pointer recognizer only to the adaptive art measurable, not the
# panel CTA or a screen-wide parent. Use latest callbacks without restarts.
main=p
p=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt';s=p.read_text()
edit('import androidx.compose.runtime.remember\n','import androidx.compose.runtime.remember\nimport androidx.compose.runtime.rememberUpdatedState\n')
edit('import org.olcbox.app.ui.theme.LocalVpnFlowDashboard\n','import org.olcbox.app.ui.theme.LocalVpnFlowDashboard\nimport org.olcbox.app.ui.activities.LocalHomeSettingsSwipe369\nimport org.olcbox.app.ui.activities.artworkSettingsSwipe369\n')
edit('    val routes=LocalHomeRoutes362.current','    val routes=LocalHomeRoutes362.current\n    val homeSettingsSwipe369=rememberUpdatedState(LocalHomeSettingsSwipe369.current)')
edit('''                    BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth(),
                        contentAlignment=Alignment.BottomCenter) {''','''                    BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth()
                        .artworkSettingsSwipe369{homeSettingsSwipe369.value},contentAlignment=Alignment.BottomCenter) {''')
p.write_text(s)
p=main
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
