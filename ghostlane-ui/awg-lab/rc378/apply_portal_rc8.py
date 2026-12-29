#!/usr/bin/env python3
"""Smooth existing Canvas ring; no service/route/asset/visibility changes."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
p=c/'FullPortal37.kt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new,n=1):
 assert s.count(old)==n,(old[:90],s.count(old))
 return s.replace(old,new)
before={str(p.relative_to(root)):sha(p)}
s=p.read_text()
a=s.index('@Stable\ninternal class RingMotionSession37')
b=s.index('internal data class FullPortal37',a)
s=s[:a]+'''@Stable
internal class RingMotionSession37 {
    var observation by mutableStateOf(RingObservation37())
        private set
    var activityPhase378 by mutableFloatStateOf(0f)
        private set
    var finishProgress378 by mutableFloatStateOf(0f)
        private set
    var velocity378=0f
        private set
    private var epoch=0L
    fun begin(mode:RingMode37,reduce:Boolean,visible:Boolean):Long {
        val old=observation
        observation=ringObserve37(old,mode,reduce,visible)
        val finishing=mode==RingMode37.On&&old.mode==RingMode37.Pending&&
            visible&&!reduce&&observation.angle<360f
        finishProgress378=if(mode==RingMode37.On&&observation.angle>=360f)1f else 0f
        if(!finishing){activityPhase378=0f;velocity378=0f}
        return ++epoch
    }
    fun owns(token:Long)=epoch==token
    fun hide() {
        ++epoch
        activityPhase378=0f;velocity378=0f
        if(observation.mode==RingMode37.On){
            observation=RingObservation37(RingMode37.On,360f)
            finishProgress378=1f
        }else finishProgress378=0f
    }
    fun pending378(token:Long,value:Float,velocity:Float){
        if(owns(token)&&observation.mode==RingMode37.Pending){
            observation=RingObservation37(RingMode37.Pending,value.coerceIn(0f,RingPartialDegrees37))
            velocity378=velocity
        }
    }
    fun activity378(token:Long,value:Float){
        if(owns(token)&&observation.mode==RingMode37.Pending)activityPhase378=portalPhase378(value)
    }
    fun finish378(token:Long,value:Float,progress:Float,phase:Float){
        if(owns(token)&&observation.mode==RingMode37.On){
            observation=RingObservation37(RingMode37.On,value.coerceIn(0f,360f))
            finishProgress378=progress.coerceIn(0f,1f)
            activityPhase378=portalPhase378(phase)
            velocity378=0f
        }
    }
}
'''+s[b:]
a=s.index('        if(ringMayFinish37(actual,visible,reduce,session.observation.angle)){')
b=s.index('\n    }\n    return FullPortal37(actual,session,visible)',a)
s=s[:a]+'''        if(ringMayFinish37(actual,visible,reduce,session.observation.angle)){
            val start=session.observation.angle
            val velocity=session.velocity378
            val phase=session.activityPhase378
            val millis=portalFinishDuration378(start)
            val held=start>=RingPartialDegrees37
            Animatable(0f).animateTo(1f,tween(millis,easing=LinearEasing)){
                val drift=if(held)phase+value*millis/PortalHoldCycleMillis378 else 0f
                session.finish378(token,portalFinishAngle378(start,velocity,millis,value),value,drift)
            }
            session.finish378(token,360f,1f,0f)
            return@LaunchedEffect
        }
        if(!ringMayAnimate37(actual,visible,reduce))return@LaunchedEffect
        val start=session.observation.angle
        val remaining=(1f-start/RingPartialDegrees37).coerceIn(0f,1f)
        val millis=(RingSweepMillis37*remaining).roundToInt().coerceAtLeast(1)
        if(remaining>0f)Animatable(0f).animateTo(1f,tween(millis,easing=LinearEasing)){
            session.pending378(token,portalPendingAngle378(start,value),portalPendingVelocity378(start,millis,value))
        }
        session.pending378(token,RingPartialDegrees37,0f)
        // One already-existing pending animation clock. Keep angle capped;
        // a traveling low-amplitude highlight conveys waiting, not progress.
        val activity=Animatable(0f)
        while(isActive&&session.owns(token)){
            if((coroutineContext[MotionDurationScale]?.scaleFactor?:1f)<=0f){session.activity378(token,0f);break}
            activity.snapTo(0f)
            activity.animateTo(1f,tween(PortalHoldCycleMillis378,easing=LinearEasing)){session.activity378(token,value)}
        }'''+s[b:]
a=s.index('private fun DrawScope.fullBase37(')
b=s.index('internal fun Modifier.capturePortalBounds37',a)
s=s[:a]+'''private fun portalPlan378(portal:FullPortal37)=portalDraw378(portal.actual,portal.session.observation,
    portal.session.finishProgress378,portal.session.activityPhase378,portal.visible)

private fun DrawScope.fullBase37(plan:PortalDraw378,off:ImageBitmap,warm:ImageBitmap,on:ImageBitmap){
    if(plan.onMix>=1f){drawImage(on);return}
    val mix=plan.warmMix
    if(mix<=0f)drawImage(off)
    else if(mix>=1f)drawImage(warm)
    else {drawImage(off);drawImage(warm,alpha=mix)}
    if(plan.onMix>0f)drawImage(on,alpha=plan.onMix)
}
private val RingClipRect378=run {
    val r=hypot(maxOf(RingX37,FullArtWidth37-RingX37),maxOf(RingY37,FullArtHeight37-RingY37))+1f
    Rect(RingX37-r,RingY37-r,RingX37+r,RingY37+r)
}
private fun Path.portalWedge378(start:Float,sweep:Float) {
    reset();moveTo(RingX37,RingY37)
    arcTo(RingClipRect378,-90f+start,sweep,false);close()
}

@Composable
internal fun FullPortalArtwork37(portal:FullPortal37,modifier:Modifier=Modifier){
    val off=imageResource(Res.drawable.portal37_full_off)
    val warm=imageResource(Res.drawable.portal37_full_warm)
    val on=imageResource(Res.drawable.portal37_full_on)
    val glow=imageResource(Res.drawable.portal37_full_glow)
    val wedge=remember{Path()}
    val highlight=remember{Path()}
    Canvas(modifier){
        registeredFull37(size.width,size.height){
            val plan=portalPlan378(portal)
            fullBase37(plan,off,warm,on)
            // Actual Off hard-gates every draw. On blends exact art and fades
            // lime glow smoothly; only real proof can complete the arc.
            if(plan.angle>0f&&plan.glowAlpha>0f){
                if(plan.angle>=360f)drawImage(glow,alpha=plan.glowAlpha)
                else {
                    wedge.portalWedge378(0f,plan.angle)
                    clipPath(wedge){drawImage(glow,alpha=plan.glowAlpha)}
                }
                if(plan.highlightAlpha>0f&&plan.highlightSweep>0f){
                    highlight.portalWedge378(plan.highlightStart,plan.highlightSweep)
                    clipPath(highlight){drawImage(glow,alpha=plan.highlightAlpha)}
                }
            }
        }
    }
}

'''+s[b:]
s=swap(s,'fullBase37(portal,off,warm,on)','fullBase37(portalPlan378(portal),off,warm,on)')
# Old FastOutSlowIn import is not used by the renderer any longer.
s=s.replace('import androidx.compose.animation.core.FastOutSlowInEasing\n','')
p.write_text(s)
added=c/'PortalMotion378.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,added)}
receipt={'base':'9849dab2fd5446bb28f532b8f060ac595964c9d7','before':before,'after':after,'version':'37.0.0-rc.8','versionCode':101008}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC8_PORTAL_CONTINUOUS_CAP_CONFIRM_BLEND_EXACT_ANCHORS_APPLIED')
