package media.musicflow.remote;

/** Android-only presentation guard for the paired Mac web interface. No playback commands. */
final class NativePlayerScript {
    private NativePlayerScript(){}
    static final String PAUSE_TIMELINE = """
(function(){
  if(window.__mfPauseTimelineV1||typeof updateTimeline!=='function'||typeof trackIdentity!=='function'||typeof timeline!=='object')return;
  const original=updateTimeline;
  let heldTrack='';
  updateTimeline=function(s){
    const t=s&&s.track;
    const key=t&&(t.id||(t.title&&t.artist))?trackIdentity(t):'';
    const same=online&&!!key&&timeline.track===key;
    const explicitReset=['seek','previous','next','select_track'].includes(pendingAction);
    if(!same||explicitReset||s.playing!==false||(Number.isFinite(s.progress)&&s.progress>0.2))heldTrack='';
    if(same&&!explicitReset&&s.playing===false&&timeline.playing&&timeline.position>2&&!Number.isFinite(s.progress))heldTrack=key;
    const pauseZero=same&&!explicitReset&&s.playing===false&&Number.isFinite(s.progress)&&s.progress>=0&&s.progress<=0.2&&timeline.position>2&&(timeline.playing||heldTrack===key);
    if(pauseZero){heldTrack=key;return original({...s,progress:null});}
    return original(s);
  };
  window.__mfPauseTimelineV1=true;
})();
""";
}
