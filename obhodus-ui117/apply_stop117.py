from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2]);cc='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/'
files={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def edit(name,before,changes):
 p=root/(cc+name);assert sha(p)==before,(name,sha(p),before);s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(name,a,s.count(a));s=s.replace(a,b)
 p.write_text(s);files[cc+name]={'before':before,'after':sha(p)}
edit('FullPortal37.kt','873c48fdd090d501d4a92a09ea78abc84d95b9a35c422f1e9834338fda4abebe',[("""  }else if(prior==RippleStage102.On&&s.takeCta113(OrbAction111.Stop)){
   s.returnCinematic113();s.stage=RippleStage102.Returning;s.frostMix=0f;s.wantedClearForReturn111()
   playCinematic114(s,false,::reduced,RippleIndex111::returnOff)
  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){
   // Proof loss: immediately neutralize in Canvas, keep last geometry,
   // finite 240ms return. No jumping to an unrelated old finish branch.
   s.stage=RippleStage102.Returning;s.frostMix=0f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow();var prev=-1L
   while(isActive){val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(reduced()||t>=8){s.static(false);break};if(t!=prev){prev=t;s.returnAlpha=1f-t/8f};withFrameNanos{it}}""","""  }else if(prior==RippleStage102.On||prior==RippleStage102.Finishing||prior==RippleStage102.OnBlend){
   // Keep the presented geometry and immediately neutralize it on proof loss.
   // Button stop is a finite fade, not a cold reverse-page playback.
   val buttonStop117=s.takeCta113(OrbAction111.Stop)
   s.stage=RippleStage102.Returning;s.frostMix=0f;s.returnAlpha=1f;s.wantedClearForReturn111()
   val mark=TimeSource.Monotonic.markNow()
   if(buttonStop117){
    val ms117=240f*(duration?.scaleFactor?:1f).coerceIn(.25f,3f)
    while(isActive){
     if(reduced()){s.static(false);break}
     val progress=(mark.elapsedNow().inWholeNanoseconds/1_000_000f/ms117).coerceIn(0f,1f)
     s.returnAlpha=returnAlpha117(progress)
     if(progress>=1f){s.static(false);break};withFrameNanos{it}
    }
   }else{
    var prev=-1L
    while(isActive){val t=RippleIndex111.tick(mark.elapsedNow().inWholeNanoseconds);if(reduced()||t>=8){s.static(false);break};if(t!=prev){prev=t;s.returnAlpha=1f-t/8f};withFrameNanos{it}}
   }""")])
edit('RippleIndex111.kt','bdf6faa2d3f5a167be99f9420736a07a9f66d88f3a4533d09e119f29802b05cd',[("internal fun cinematicCanPublish114(owner:Long,current:Long,desired:Boolean)=owner==current&&desired","internal fun cinematicCanPublish114(owner:Long,current:Long,desired:Boolean)=owner==current&&desired\n\ninternal fun returnAlpha117(progress:Float):Float{val t=progress.coerceIn(0f,1f);return 1f-t*t*(3f-2f*t)}\ninternal fun showIndependentOrb117(disconnected:Boolean,originalOwns:Boolean,fallback:Boolean)=!originalOwns&&(disconnected||fallback)")])
edit('HomeScreenContent.kt','5311b7fdf572f48b78883486aaec832a96b08fb3200f39335a2e4b091f747f65',[("val orb111=rememberInteractiveOrb111(orbVisible111,phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed||cinematicFallback113)","val orb111=rememberInteractiveOrb111(orbVisible111,showIndependentOrb117(phase==ObhodusPhase.Disconnected||phase==ObhodusPhase.Failed,originalOwnsOrb113,cinematicFallback113))")])
s=(root/(cc+'FullPortal37.kt')).read_text();i=s.index('val buttonStop117=s.takeCta113');j=s.index('  }else {s.static(false,preserveIntent=',i);branch=s[i:j]
assert 'playCinematic114' not in branch and 's.present(' not in branch and 's.wantedClearForReturn111()' in branch and 'if(buttonStop117)' in branch
assert 'private fun DrawScope.full111' in s and 'val neutral=!proof&&(shown.id==RippleIndex111.ON||s.stage==RippleStage102.Finishing||s.stage==RippleStage102.OnBlend||s.stage==RippleStage102.On||s.stage==RippleStage102.Returning)' in s
assert 'RippleIndex111::returnOff' not in s
assert 'showIndependentOrb117' in (root/(cc+'HomeScreenContent.kt')).read_text()
out.write_text(json.dumps({'files':files,'accepted_button_only_smooth_fade':True,'no_reverse_page_decode':True,'proof_loss_neutral_immediately':True,'gesture_external_unchanged':True,'independent_orb_baked_exclusive':True,'finite_visible_return':True},indent=2,sort_keys=True)+'\n')
