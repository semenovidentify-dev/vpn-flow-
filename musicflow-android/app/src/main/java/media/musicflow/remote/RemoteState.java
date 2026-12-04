package media.musicflow.remote;

import org.json.JSONObject;

/** Values are the Mac 0.38 contract: seconds, volume 0..100, nullable playback. */
final class RemoteState {
    final boolean online, playing, playbackKnown, seek;
    final String id, title, artist, cover;
    final long positionMs, durationMs;
    final int volume;

    RemoteState(JSONObject response) {
        JSONObject s=response.optJSONObject("state");
        if(s==null)s=new JSONObject();
        JSONObject track=s.optJSONObject("track");
        if(track==null)track=new JSONObject();
        online=response.optBoolean("online",false);
        playbackKnown=s.opt("playing") instanceof Boolean;
        playing=playbackKnown&&s.optBoolean("playing");
        id=track.optString("id",""); title=track.optString("title","");
        artist=track.optString("artist",""); cover=track.optString("cover","");
        durationMs=millis(s,"duration");
        long position=millis(s,"progress");
        positionMs=position<0?-1:durationMs>0?Math.min(durationMs,position):position;
        JSONObject capabilities=s.optJSONObject("capabilities");
        seek=capabilities!=null&&capabilities.optBoolean("seek",false)&&durationMs>0&&positionMs>=0;
        Object v=s.opt("volume");
        double n=v instanceof Number?((Number)v).doubleValue():Double.NaN;
        volume=Double.isFinite(n)&&n>=0&&n<=100?(int)Math.round(n):-1;
    }
    private static long millis(JSONObject o,String key){
        Object v=o.opt(key);double n=v instanceof Number?((Number)v).doubleValue():Double.NaN;
        return Double.isFinite(n)&&n>=0&&n<=86400?Math.round(n*1000):-1;
    }
}
