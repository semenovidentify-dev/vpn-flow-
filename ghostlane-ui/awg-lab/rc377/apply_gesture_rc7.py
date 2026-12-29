#!/usr/bin/env python3
"""Root gesture-only fix; RC5/6 appearance policy and all VPN actions untouched."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities'
p=a/'AndroidMainScreen.kt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new,n=1):
 assert s.count(old)==n,(old[:90],s.count(old))
 return s.replace(old,new)
before={str(p.relative_to(root)):sha(p)}
s=p.read_text()
s=swap(s,'''    var settingsMoving by remember { mutableStateOf(false) }''','''    var settingsMoving by remember { mutableStateOf(false) }
    var settingsSettleTargetOpen377 by remember { mutableStateOf(false) }
    var settingsSettleRetarget377 by remember { mutableStateOf(false) }''')
s=swap(s,'''    fun settleSettings(open: Boolean, releaseVelocity: Float = 0f, hapticOnOpen: Boolean = false) {
        settingsMotionJob?.cancel()''','''    fun settleSettings(open: Boolean, releaseVelocity: Float = 0f, hapticOnOpen: Boolean = false,
                       allowRetarget377:Boolean=false) {
        settingsMotionJob?.cancel()
        settingsSettleTargetOpen377=open
        settingsSettleRetarget377=allowRetarget377''')
s=swap(s,'''            settingsMoving = false
        }
    }

    // V26: a single stable pointer target outside both moving screens.
    val canOpenSettings by rememberUpdatedState(
        !isAppSettingsOpen && !settingsMoving && currentScreen is AppScreen.Home
    )
    val canCloseSettings370 by rememberUpdatedState(isAppSettingsOpen && !settingsMoving && settingsRootAllowsSwipe370)
    val motionInProgress by rememberUpdatedState(settingsMoving)
    val beginPull by rememberUpdatedState<(Boolean) -> Unit>({ opening ->
        settingsMotionJob?.cancel()
        if (opening) {
            appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        }
        settingsFraction.floatValue = if (opening) 1f else 0f
        settingsMoving = true
        isAppSettingsOpen = true
    })
    val finishPull by rememberUpdatedState<(Boolean, Float, Boolean) -> Unit>({ open, velocity, haptic -> settleSettings(open, velocity, haptic) })''','''            settingsMoving = false
            settingsSettleRetarget377=false
        }
    }

    // Read snapshot-backed values at the pointer event, not a Boolean captured
    // on the previous recomposition. A root settle can be taken over, without
    // resetting the displayed fraction; nested settings/icon dialogs cannot.
    val gestureSnapshot377 by rememberUpdatedState<()->SettingsGestureSnapshot377>({
        SettingsGestureSnapshot377(currentScreen is AppScreen.Home,isAppSettingsOpen,
            settingsMoving,settingsRootAllowsSwipe370,settingsSettleRetarget377)
    })
    val beginPull377 by rememberUpdatedState<(Boolean,Float,Float)->SettingsPullStart377>({ opening,travel,slop ->
        val takeover=settingsMoving&&settingsSettleRetarget377
        val start=if(takeover)settingsFraction.floatValue else if(opening)1f else 0f
        val fallback=if(takeover)settingsSettleTargetOpen377 else !opening
        settingsMotionJob?.cancel()
        if(opening&&!isAppSettingsOpen)appSettingsInitialRoute=AppSettingsInitialRoute.Hub
        settingsFraction.floatValue=start
        settingsSettleRetarget377=false
        settingsMoving=true
        isAppSettingsOpen=true
        SettingsPullStart377(start,fallback,if(takeover)travel else slop)
    })
    val finishPull by rememberUpdatedState<(Boolean, Float, Boolean) -> Unit>({ open, velocity, haptic ->
        settleSettings(open, velocity, haptic,allowRetarget377=true)
    })''')
i=s.index('            val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)')
j=s.index('            val rootRect=rootBounds369.value?:return@awaitEachGesture',i)
s=s[:i]+'''            val down=awaitFirstDown(requireUnconsumed=false,pass=PointerEventPass.Initial)
            val initial=gestureSnapshot377()
            if(!initial.canOpen&&!initial.canClose&&!initial.moving)return@awaitEachGesture
'''+s[j:]
i=s.index('            if(!SettingsOpenGesture369.eligible(opening||closing,x,y,limits))return@awaitEachGesture')
j=s.index('\n        }\n    }) {\n    if (!isAppSettingsOpen || settingsMoving)',i)
s=s[:i]+'''            // Leave both genuine Android Back edges and bars alone even while
            // settling. Interior taps/vertical drags during a settle are blocked,
            // but another intentional horizontal pull may take over a root settle.
            if(!SettingsOpenGesture369.eligible(initial.canOpen||initial.canClose||initial.moving,x,y,limits))return@awaitEachGesture
            val blockTouches=initial.moving
            if(blockTouches)down.consume()
            if(blockTouches&&!initial.settleRetarget){
                do {
                    val event=awaitPointerEvent(PointerEventPass.Initial)
                    event.changes.forEach{it.consume()}
                }while(event.changes.any{it.pressed})
                return@awaitEachGesture
            }
            val viewport=size.width.toFloat().coerceAtLeast(1f)
            var pull:SettingsPullStart377?=null
            var opening=false;var cancelled=false;var pressed=true
            var travel=0f;var peak=0f;var progress=0f;var velocityX=0f
            var elapsed=0L;var samples=1
            val slop=viewConfiguration.touchSlop
            val tracker=VelocityTracker()
            tracker.addPosition(down.uptimeMillis,down.position)
            try {
                while(true){
                    val event=awaitPointerEvent(PointerEventPass.Initial)
                    pressed=event.changes.any{it.pressed}
                    val change=event.changes.firstOrNull{it.id==down.id}
                    if(change==null||event.changes.size!=1){
                        cancelled=true
                        if(blockTouches||pull!=null)event.changes.forEach{it.consume()}
                        break
                    }
                    val dx=change.position.x-down.position.x
                    val dy=change.position.y-down.position.y
                    elapsed=(change.uptimeMillis-down.uptimeMillis).coerceAtLeast(0L)
                    if(change.isConsumed){cancelled=true;break}
                    tracker.addPosition(change.uptimeMillis,change.position);samples++
                    if(pull==null){
                        when(settingsIntent377(dx,dy,slop,initial.canOpen,initial.canClose)){
                            SettingsGestureIntent377.Reject->{
                                if(blockTouches)change.consume()
                                break
                            }
                            SettingsGestureIntent377.Wait->{
                                if(blockTouches)change.consume()
                                if(!change.pressed)break
                                if(!blockTouches){
                                    val final=awaitPointerEvent(PointerEventPass.Final)
                                    val child=final.changes.firstOrNull{it.id==down.id}
                                    if(child==null||settingsChildVerticalClaim377(dx,dy,
                                        change.position.x-change.previousPosition.x,
                                        change.position.y-change.previousPosition.y,child.isConsumed))break
                                }
                                continue
                            }
                            SettingsGestureIntent377.Open->opening=true
                            SettingsGestureIntent377.Close->opening=false
                        }
                        val latest=gestureSnapshot377()
                        if(!(if(opening)latest.canOpen else latest.canClose)){
                            if(blockTouches)change.consume()
                            break
                        }
                        travel=if(opening)-dx else dx
                        pull=beginPull377(opening,travel,slop)
                    }
                    val start=checkNotNull(pull)
                    travel=if(opening)-dx else dx
                    peak=maxOf(peak,travel)
                    progress=settingsDragProgress377(travel,start.anchorPx,viewport)
                    settingsFraction.floatValue=settingsHidden377(start.hidden,opening,progress)
                    change.consume()
                    if(!change.pressed){
                        velocityX=runCatching{tracker.calculateVelocity().x}.getOrDefault(0f)
                        break
                    }
                }
                // A stream already captured during a root settle, or owned by
                // this horizontal recognizer, cannot turn into a child tap.
                if((blockTouches||pull!=null)&&pressed){
                    do {
                        val event=awaitPointerEvent(PointerEventPass.Initial)
                        event.changes.forEach{it.consume()}
                    }while(event.changes.any{it.pressed})
                }
            }catch(e:CancellationException){cancelled=true;throw e}
            finally{
                pull?.let { start ->
                    val dp=1.dp.toPx()
                    val committed=settingsCommit377(progress,travel/dp,peak/dp,
                        (if(opening)-velocityX else velocityX)/dp,elapsed,samples,cancelled)
                    val open=if(committed)opening else start.fallbackOpen
                    finishPull(open,0f,opening&&committed)
                }
            }'''+s[j:]
s=swap(s,'''        onAppSettingsClick = {
            appSettingsInitialRoute = AppSettingsInitialRoute.Hub
            settleSettings(true)
        },''','''        onAppSettingsClick = {
            appSettingsInitialRoute = AppSettingsInitialRoute.Hub
            settleSettings(true,allowRetarget377=true)
        },''')
s=swap(s,'            onDismiss = { settleSettings(false) },','            onDismiss = { settleSettings(false,allowRetarget377=settingsRootAllowsSwipe370) },')
p.write_text(s)
added=c/'SettingsGesture377.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,added)}
receipt={'base':'c8a656a215e335fe57c9afee7f4389c6cb9a4e0c','before':before,'after':after,'version':'37.0.0-rc.7','versionCode':101007}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC7_ROOT_GESTURE_RELIABILITY_EXACT_ANCHORS_APPLIED')
