#!/usr/bin/env python3
"""UI-only patch atop the exact 36.0.9 source. No VPN or transport changes."""
from pathlib import Path
import sys,re
root=Path(sys.argv[1])/'sharedUI/src'
android=root/'androidMain/kotlin/org/olcbox/app/ui/activities'
p=android/'AndroidMainScreen.kt';s=p.read_text()
def one(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b,1)
one('    val settingsHapticView = LocalView.current','    val settingsHapticView = LocalView.current\n    var settingsRootAllowsSwipe370 by remember { mutableStateOf(false) }')
# Keep a short duration even for tiny cancellations; no spring snap or overshoot.
a=s.index('                val velocity = if ((target - start)');b=s.index('                ) { settingsFraction.floatValue = value }',a)+len('                ) { settingsFraction.floatValue = value }')
s=s[:a]+'''                motion.animateTo(
                    targetValue = target,
                    animationSpec = androidx.compose.animation.core.tween(
                        durationMillis = (180 + 200 * abs(target-start)).toInt(),
                        easing = androidx.compose.animation.core.FastOutSlowInEasing
                    )
                ) { settingsFraction.floatValue = value }'''+s[b:]
one('    val motionInProgress by rememberUpdatedState(settingsMoving)','''    val canCloseSettings370 by rememberUpdatedState(isAppSettingsOpen && !settingsMoving && settingsRootAllowsSwipe370)
    val motionInProgress by rememberUpdatedState(settingsMoving)''')
a=s.index('            val rootRect=rootBounds369.value');b=s.index('        }\n    }) {\n    if (!isAppSettingsOpen',a)
s=s[:a]+'''            val opening = canOpenSettings
            val closing = canCloseSettings370
            if(!opening && !closing)return@awaitEachGesture
            val rootRect=rootBounds369.value?:return@awaitEachGesture
            val insets=androidx.core.view.ViewCompat.getRootWindowInsets(settingsHapticView)
                ?.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemGestures())
            val left=(insets?.left?:0).toFloat()
            val right=(insets?.right?:0).toFloat()
            val x=rootRect.left+down.position.x
            val y=rootRect.top+down.position.y
            if(opening){
                val artRect=artworkBounds369.value?:return@awaitEachGesture
                val limits=SettingsOpenGesture369.measuredBounds(rootRect.left,rootRect.right,
                    SettingsOpenGesture369.Bounds(artRect.left,artRect.top,artRect.right,artRect.bottom),
                    left,right,24.dp.toPx(),8.dp.toPx(),32.dp.toPx())
                if(!SettingsOpenGesture369.eligible(true,x,y,limits))return@awaitEachGesture
            } else {
                // Both system edges remain Android Back; interior horizontal gestures
                // can leave only the root settings screen. Vertical scrolling is untouched.
                if(x < rootRect.left+maxOf(24.dp.toPx(),left+8.dp.toPx()) ||
                    x > rootRect.right-maxOf(24.dp.toPx(),right+8.dp.toPx()))return@awaitEachGesture
            }
            val viewport=size.width.toFloat().coerceAtLeast(1f)
            var dragging=false;var cancelled=false
            var travel=0f;var progress=0f;var velocityX=0f
            val slop=viewConfiguration.touchSlop
            val tracker=VelocityTracker()
            tracker.addPosition(down.uptimeMillis,down.position)
            try {
                while(true){
                    val event=awaitPointerEvent(PointerEventPass.Initial)
                    val change=event.changes.firstOrNull{it.id==down.id}
                    if(change==null||event.changes.size!=1){cancelled=true;break}
                    val dx=change.position.x-down.position.x
                    val dy=change.position.y-down.position.y
                    val directedDx=if(opening)dx else -dx
                    travel=-directedDx
                    if(change.isConsumed){cancelled=true;break}
                    tracker.addPosition(change.uptimeMillis,change.position)
                    if(!dragging){
                        when(SettingsOpenGesture369.intention(directedDx,dy,slop)){
                            SettingsOpenGesture369.Intent.Reject->break
                            SettingsOpenGesture369.Intent.Wait->if(change.pressed)continue else break
                            SettingsOpenGesture369.Intent.Open->Unit
                        }
                        if(!(if(opening)canOpenSettings else canCloseSettings370))break
                        dragging=true;beginPull(opening)
                    }
                    progress=1f-SettingsOpenGesture369.fraction(directedDx,slop,viewport)
                    settingsFraction.floatValue=if(opening)1f-progress else progress
                    change.consume()
                    if(!change.pressed){
                        velocityX=tracker.calculateVelocity().x
                        break
                    }
                }
            }catch(e:CancellationException){cancelled=true;throw e}
            finally{
                if(dragging){
                    val committed=SettingsOpenGesture369.shouldCommitOpening(progress,travel/1.dp.toPx(),
                        (if(opening)-velocityX else velocityX)/1.dp.toPx(),cancelled)
                    val open=if(opening)committed else !committed
                    finishPull(open,0f,opening&&committed)
                }
            }
'''+s[b:]
# A crossfade with a short, soft parallax slide rather than a full-screen sharp edge.
one('            translationX = size.width * settingsFraction.floatValue.coerceIn(0f,1f)','''            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            translationX = 12.dp.toPx() * hidden
            alpha = 1f-hidden
            // The complete opaque settings page is composited as a single layer.
            // A slight, bounded blur during motion gently dissolves the hard edge.
            renderEffect = if(hidden>0.015f && hidden<0.985f && android.os.Build.VERSION.SDK_INT>=31)
                androidx.compose.ui.graphics.BlurEffect(5.dp.toPx()*hidden,5.dp.toPx()*hidden) else null''')
one('            onDismiss = { settleSettings(false) },','            onDismiss = { settleSettings(false) },\n            onDismissGesturePriorityChanged = { settingsRootAllowsSwipe370=it },')
p.write_text(s)
p=android/'AndroidAppSettingsSheets.kt';s=p.read_text()
# Root route qualifies even if scrolling vertically; horizontal direction fence handles it.
one('(route == AppSettingsRoute.ConnectionSettings && rootAtTop344)','(directSettings && route == AppSettingsRoute.ConnectionSettings)')
a=s.index('    val tint=if(dark)Color(0xFF101E29)');b=s.index('        MaterialTheme(colorScheme=glass) {',a)
s=s[:a]+'''    // Clean opaque glass base: avoid muddy sampling of photographic beige/red
    // and prevent translucent full-screen Dialogs showing the previous page.
    val base=if(dark)Color(0xFF18232D) else Color(0xFFF0F4F7)
    val glass=original.copy(
        background=base,
        surface=if(dark)Color(0xFF26323C) else Color.White,
        surfaceContainerLowest=if(dark)Color(0xFF26323C) else Color(0xFFFDFEFF),
        surfaceContainerLow=if(dark)Color(0xFF26323C) else Color(0xFFFCFDFE),
        surfaceContainer=if(dark)Color(0xFF25313B) else Color(0xFFF7FAFC),
        surfaceContainerHigh=if(dark)Color(0xFF2C3943) else Color(0xFFF2F6F9),
        surfaceContainerHighest=if(dark)Color(0xFF33404B) else Color(0xFFEBF0F5))
    val wash=androidx.compose.ui.graphics.Brush.verticalGradient(
        if(dark)listOf(Color(0xFF263747),base,Color(0xFF202C37))
        else listOf(Color(0xFFE5EDF5),Color(0xFFF5F7FA),Color(0xFFE9EFF4)))
    Box(Modifier.fillMaxSize().background(wash)) {
'''+s[b:]
# Both legacy source forms are known; remove just visual privacy disclaimer,
# never touch diagnostic redaction/copy/save.
pattern=r'(?m)^        Text\(stringResource\(Res\.string\.obhodus_error_journal_privacy\),\s*[^\n]*\)\n(?:        Spacer\(Modifier\.height\(\d+\.dp\)\)\n)?'
s,n=re.subn(pattern,'',s)
assert n<=1 and 'Text(stringResource(Res.string.obhodus_error_journal_privacy)' not in s
p.write_text(s)
p=root/'commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt';s=p.read_text()
one('AdaptiveAction369.Start->"Разблокировать $routeName"','AdaptiveAction369.Start->"Разблокировать"')
p.write_text(s)
print('UI370_BIDIRECTIONAL_SOFT_TRANSITION_OPAQUE_SETTINGS_CLEAN_COPY_APPLIED')
