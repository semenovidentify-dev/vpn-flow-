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
s=s[:a]+'''    // Keep the proven screen-root drag recognizer. The passive art reports
    // actual measured bounds; there is no competing child pointer recognizer
    // or arbitrary height fraction that could reject the short-screen swipe.
    val rootBounds369=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val artworkBounds369=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    Box(Modifier.fillMaxSize().onGloballyPositioned{rootBounds369.value=it.boundsInRoot()}.pointerInput(Unit) {
        awaitEachGesture {
            val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)
            if(motionInProgress){
                // No new touches may reach either screen during a finite settle.
                down.consume()
                do {
                    val event=awaitPointerEvent(PointerEventPass.Initial)
                    event.changes.forEach{it.consume()}
                }while(event.changes.any{it.pressed})
                return@awaitEachGesture
            }
            val rootRect=rootBounds369.value?:return@awaitEachGesture
            val artRect=artworkBounds369.value?:return@awaitEachGesture
            val insets=androidx.core.view.ViewCompat.getRootWindowInsets(settingsHapticView)
                ?.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemGestures())
            val limits=SettingsOpenGesture369.measuredBounds(rootRect.left,rootRect.right,
                SettingsOpenGesture369.Bounds(artRect.left,artRect.top,artRect.right,artRect.bottom),
                (insets?.left?:0).toFloat(),(insets?.right?:0).toFloat(),24.dp.toPx(),8.dp.toPx(),32.dp.toPx())
            if(!SettingsOpenGesture369.eligible(canOpenSettings,rootRect.left+down.position.x,
                    rootRect.top+down.position.y,limits))return@awaitEachGesture
            // No Main-pass down guard: the measured artwork excludes every
            // interactive CTA/gear target by geometry. Leave all pre-slop
            // events unconsumed so vertical scrolling can behave normally.
            val viewport=size.width.toFloat().coerceAtLeast(1f)
            var dragging=false;var hapticSent=false;var cancelled=false
            var dx=0f;var dy=0f;var velocityX=0f;var fraction=1f
            val slop=viewConfiguration.touchSlop
            val tracker=VelocityTracker()
            tracker.addPosition(down.uptimeMillis,down.position)
            try {
                while(true){
                    val event=awaitPointerEvent(PointerEventPass.Initial)
                    val change=event.changes.firstOrNull{it.id==down.id}
                    if(change==null||event.changes.size!=1){cancelled=true;break}
                    // Absolute displacement includes any final UP movement;
                    // incremental pressed deltas can be coalesced while the
                    // first settings frame is being composed.
                    dx=change.position.x-down.position.x
                    dy=change.position.y-down.position.y
                    if(!change.pressed){
                        if(!dragging&&!change.isConsumed&&canOpenSettings&&
                            SettingsOpenGesture369.intention(dx,dy,slop)==SettingsOpenGesture369.Intent.Open){
                            dragging=true;beginPull(true)
                        }
                        if(dragging){
                            fraction=SettingsOpenGesture369.fraction(dx,slop,viewport)
                            val progress=1f-fraction
                            settingsFraction.floatValue=1f-progress*(0.78f+0.22f*progress)
                            change.consume();tracker.addPosition(change.uptimeMillis,change.position)
                            velocityX=tracker.calculateVelocity().x
                        }
                        break
                    }
                    if(change.isConsumed){cancelled=true;break}
                    tracker.addPosition(change.uptimeMillis,change.position)
                    if(!dragging){
                        when(SettingsOpenGesture369.intention(dx,dy,slop)){
                            SettingsOpenGesture369.Intent.Reject->break
                            SettingsOpenGesture369.Intent.Wait->continue
                            SettingsOpenGesture369.Intent.Open->Unit
                        }
                        if(!canOpenSettings)break
                        dragging=true;beginPull(true)
                    }
                    fraction=SettingsOpenGesture369.fraction(dx,slop,viewport)
                    change.consume()
                    val progress=1f-fraction
                    settingsFraction.floatValue=1f-progress*(0.78f+0.22f*progress)
                    if(!hapticSent&&SettingsOpenGesture369.shouldCommitOpening(progress,-dx/1.dp.toPx(),0f,false)){
                        hapticSent=true;settingsHapticView.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)
                    }
                }
            }catch(e:CancellationException){cancelled=true;throw e}
            finally{
                if(dragging){
                    val commit=SettingsOpenGesture369.shouldCommitOpening(1f-fraction,-dx/1.dp.toPx(),-velocityX/1.dp.toPx(),cancelled)
                    finishPull(commit,if(cancelled)0f else velocityX/viewport,commit&&!hapticSent)
                }
            }
        }
    }) {
    if (!isAppSettingsOpen || settingsMoving) {
    Box(
        Modifier.fillMaxSize()
            .then(if (isAppSettingsOpen) Modifier.clearAndSetSemantics {} else Modifier)
'''+s[b:]
edit('        org.olcbox.app.ui.features.home.LocalHomeRoutes362 provides routes362,',
    '        org.olcbox.app.ui.features.home.LocalHomeRoutes362 provides routes362,\n        LocalHomeSettingsArtworkBounds369 provides { bounds->artworkBounds369.value=bounds },')
edit('import androidx.compose.ui.layout.onSizeChanged\n','import androidx.compose.ui.layout.onGloballyPositioned\nimport androidx.compose.ui.layout.boundsInRoot\n')
edit('            translationY = size.height * settingsFraction.floatValue.coerceIn(0f,1f)','            translationX = size.width * settingsFraction.floatValue.coerceIn(0f,1f)')
edit('''            onDismissGesturePriorityChanged = { settingsDismissFromContent.value = it },
            onSharedTitleVisibilityChanged = { sharedSettingsTitleVisible = it },
            glassBackdrop = glassBackdrop,
''','')
for imp in ['androidx.compose.foundation.layout.WindowInsets','androidx.compose.ui.layout.onSizeChanged','androidx.compose.ui.platform.LocalDensity','androidx.compose.ui.graphics.RenderEffect','androidx.compose.ui.graphics.BlurEffect','androidx.compose.runtime.derivedStateOf','androidx.compose.ui.draw.drawWithContent']:
 s=s.replace('import '+imp+'\n','')
p.write_text(s)
q=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/SettingsOpenGesture369.kt';q.write_bytes((here/q.name).read_bytes())
q=q.with_name('HomeSettingsSwipe369.kt');q.write_bytes((here/q.name).read_bytes())
# Only report passive layout geometry from the artwork. The screen-root
# recognizer uses measured bounds and actual Android system gesture insets.
main=p
p=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt';s=p.read_text()
edit('import org.olcbox.app.ui.theme.LocalVpnFlowDashboard\n','import org.olcbox.app.ui.theme.LocalVpnFlowDashboard\nimport org.olcbox.app.ui.activities.LocalHomeSettingsArtworkBounds369\nimport org.olcbox.app.ui.activities.reportHomeSettingsArtwork369\n')
edit('    val routes=LocalHomeRoutes362.current','    val routes=LocalHomeRoutes362.current\n    val reportArtwork369=LocalHomeSettingsArtworkBounds369.current')
edit('''                    BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth(),
                        contentAlignment=Alignment.BottomCenter) {''','''                    BoxWithConstraints(Modifier.widthIn(max=500.dp).fillMaxWidth()
                        .reportHomeSettingsArtwork369(reportArtwork369),contentAlignment=Alignment.BottomCenter) {''')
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
