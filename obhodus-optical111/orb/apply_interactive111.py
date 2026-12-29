#!/usr/bin/env python3
"""Apply after every verified 1.1.0 overlay & water-only playback pack. No network changes."""
from pathlib import Path
import sys, shutil, hashlib, json
root=Path(sys.argv[1]);here=Path(__file__).parent
common=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
android=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
portal=common/'PortalArtwork371.kt'; home=common/'HomeScreenContent.kt'
def swap(s,old,new):
 assert s.count(old)==1, (old[:120],s.count(old));return s.replace(old,new)
# Root's existing initial-pass horizontal settings recognizer delegates only the
# moving sphere and the intentional invisible stop zone, not water/background.
p=portal.read_text();p=swap(p,'    val ripple102=RippleSession101()','    val ripple102=RippleSession101()\n    var orbClaim111: ((Float,Float,Float,Float)->Boolean)? = null\n    var orbSafeInput111=false');portal.write_text(p)
a=android.read_text()
a=swap(a,'            val initial=gestureSnapshot377()','            portalSession371.orbSafeInput111=false\n            val initial=gestureSnapshot377()')
a=swap(a,'            if(!SettingsOpenGesture369.eligible(initial.canOpen||initial.canClose||initial.moving,x,y,limits))return@awaitEachGesture','''            if(!SettingsOpenGesture369.eligible(initial.canOpen||initial.canClose||initial.moving,x,y,limits))return@awaitEachGesture
            portalSession371.orbSafeInput111=initial.canOpen&&!initial.moving
            if(portalSession371.orbSafeInput111&&portalSession371.orbClaim111?.invoke(
                down.position.x,down.position.y,size.width.toFloat(),size.height.toFloat())==true)return@awaitEachGesture''')
android.write_text(a)
h=home.read_text()
old='''    val fullPortalBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val settingsAppearance374=LocalSettingsHomeAppearance374.current
    Box(modifier.fillMaxSize()) {
    if(portal37!=null) FullPortalArtwork37(portal37,Modifier.matchParentSize().capturePortalBounds37(fullPortalBounds37)
        .graphicsLayer {
            val motion=settingsAppearance374()
            renderEffect=if(motion.artBlurPx>0f)
                androidx.compose.ui.graphics.BlurEffect(motion.artBlurPx,motion.artBlurPx,
                    androidx.compose.ui.graphics.TileMode.Clamp) else null
        })'''
new='''    val fullPortalBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val settingsAppearance374=LocalSettingsHomeAppearance374.current
    val interactiveArtBounds111=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val interactivePanelBounds111=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    val orbOwner111=LocalPortalSession371.current
    val orbAction111=when {
        blocked||routes==null||routes.systemManaged||phase==ObhodusPhase.Stopping->OrbAction111.None
        adaptive369?.action==AdaptiveAction369.Start->OrbAction111.Start
        adaptive369?.action==AdaptiveAction369.Stop&&adaptive369?.active==true->OrbAction111.Stop
        adaptive369?.action==AdaptiveAction369.Cancel->OrbAction111.Cancel
        else->OrbAction111.None
    }
    val orbVisible111=portal37?.visible==true
    val orb111=rememberInteractiveOrb111(orbVisible111,phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed)
    val orbEligible111:(Float,Float)->Boolean={x,y->
        val frame=fullPortalBounds37.value;val area=interactiveArtBounds111.value
        val point=frame?.let{androidx.compose.ui.geometry.Offset(x+it.left,y+it.top)}
        point!=null&&orbAreaEligible111(orbOwner111?.orbSafeInput111==true,area?.contains(point)==true,interactivePanelBounds111.value?.contains(point))
    }
    SideEffect {
        orbOwner111?.orbClaim111={x,y,w,h->
            val t=if(orbVisible111&&orb111.image!=null&&orbEligible111(x,y))orbTouch111(orbLogical111(x,y,w,h),orbAction111,orb111.ball)else OrbTouch111.Outside
            t==OrbTouch111.VisibleOrb||t==OrbTouch111.HiddenZone
        }
    }
    DisposableEffect(orbOwner111){onDispose{orbOwner111?.orbClaim111=null;orbOwner111?.orbSafeInput111=false}}
    val orbDispatch111:()->Unit={
        if(routes!=null&&adaptive369!=null&&!blocked&&!routes.systemManaged)when(orbAction111){
            OrbAction111.Start->if(adaptive369.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()
            OrbAction111.Stop,OrbAction111.Cancel->routes.onStopOwned(adaptive369.active)
            OrbAction111.None->Unit
        }
    }
    val orbInput111=Modifier.interactiveOrbGestures111(orb111,orbAction111,adaptive369?.route,orbVisible111,orbEligible111,orbDispatch111)
    Box(modifier.fillMaxSize().then(if(portal37!=null)orbInput111 else Modifier)) {
    if(portal37!=null) {
      // Preserve the approved root settings transition: both water and ball
      // belong to the same underlying blurred artwork, never to the menu.
      Box(Modifier.matchParentSize().capturePortalBounds37(fullPortalBounds37).graphicsLayer {
        val motion=settingsAppearance374()
        renderEffect=if(motion.artBlurPx>0f)
            androidx.compose.ui.graphics.BlurEffect(motion.artBlurPx,motion.artBlurPx,
                androidx.compose.ui.graphics.TileMode.Clamp) else null
      }) {
        FullPortalArtwork37(portal37,Modifier.matchParentSize())
        val refraction111=when {
            orbStaticOff111(portal37.actual==RingMode37.Off,portal37.session.stage==RippleStage102.Off,
                phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed)->portal37.session.off
            orbStaticOn111(portal37.actual==RingMode37.On,portal37.session.stage==RippleStage102.On,
                phase==ObhodusPhase.Connected&&adaptive369?.active==true)->portal37.session.on
            else->null
        }
        InteractiveOrbArtwork111(orb111,orbVisible111,refraction111,Modifier.matchParentSize())
      }
    }'''
h=swap(h,old,new)
h=swap(h,'Box(Modifier.fillMaxWidth().reportHomeSettingsArtwork369(reportArtwork369))','Box(Modifier.fillMaxWidth().reportHomeSettingsArtwork369(reportArtwork369).capturePortalBounds37(interactiveArtBounds111))')
h=swap(h,'val cardBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }','val cardBounds37=interactivePanelBounds111')
if 'import androidx.compose.runtime.SideEffect' not in h and 'import androidx.compose.runtime.*' not in h:
 h=swap(h,'import androidx.compose.runtime.Composable','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.SideEffect\nimport androidx.compose.runtime.DisposableEffect') if 'import androidx.compose.runtime.DisposableEffect' not in h else swap(h,'import androidx.compose.runtime.Composable','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.SideEffect')
assert '.onStopOwned(choice.active)' in h,'exact CTA dispatch signature changed'
home.write_text(h)
for src in (here/'src').glob('*.kt'):
 dest=common/src.name;assert not dest.exists();shutil.copyfile(src,dest)
# Asset is deliberately supplied by the release integration, no baked sphere in
# water-only art permitted; old renderer is preserved in 1.1.0, not this variant.
asset=root/'sharedUI/src/commonMain/composeResources/files/optical_ripple/interactive-orb.webp'
sprite=here/"assets/interactive-orb.webp"
assert sprite.is_file() and sprite.stat().st_size<=160000
assert hashlib.sha256(sprite.read_bytes()).hexdigest()=="31541d7a7f5d239a17ccc304f633f2a208181452a06c626b5f9ee69d0912fddb"
if asset.exists():assert asset.read_bytes()==sprite.read_bytes(),"conflicting orb sprite"
else:shutil.copyfile(sprite,asset)
print('OBHODUS111_INTERACTIVE_EXACT_ANCHORS_APPLIED',json.dumps({str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in [home,android,portal,common/'InteractiveOrb111.kt',common/'OrbGesturePolicy111.kt',asset]},sort_keys=True))
