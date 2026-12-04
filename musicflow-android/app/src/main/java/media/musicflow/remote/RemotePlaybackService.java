package media.musicflow.remote;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioManager;
import android.media.MediaMetadata;
import android.media.VolumeProvider;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.SystemClock;
import java.util.ArrayDeque;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** Remote controls only. The Mac plays audio; this service never holds an audio/wake lock. */
public final class RemotePlaybackService extends Service {
    static RemotePlaybackService current;
    private static final String CHANNEL="musicflow_remote";
    private static final int NOTICE=38;
    private static final String DISMISS="dismiss";
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final ArrayDeque<Action> actions=new ArrayDeque<>();
    private final VolumeRequest volumeRequest=new VolumeRequest();
    private MediaSession session;
    private final ArtworkLoader artwork=new ArtworkLoader();
    private android.graphics.Bitmap albumArt;
    private String artworkKey="",artworkFailed="";
    private long artworkRetryAt;
    private boolean artworkBusy;
    private int artworkRevision;
    private VolumeProvider volume;
    private RemoteClient client;
    private RemoteState state;
    private String origin="",key="",error="",metadataKey="",notificationKey="";
    private boolean busy,foregroundUi,destroyed,notificationStarted,controlsEnabled=true;
    private int generation,failures,settleChecks;
    private long publishedPosition=PlaybackState.PLAYBACK_POSITION_UNKNOWN;
    private final MediaPositionGuard positionGuard=new MediaPositionGuard();
    private long lastStateAt,pausedAt,lastUiAt;
    private final Runnable refreshTask=()->refresh(false);
    private final Runnable drainTask=this::drain;
    private static final class Action{
        final String name;final Object value;
        Action(String name,Object value){this.name=name;this.value=value;}
    }

    @Override public void onCreate(){
        super.onCreate();current=this;
        NotificationManager manager=getSystemService(NotificationManager.class);
        NotificationChannel channel=new NotificationChannel(CHANNEL,"Управление музыкой на Mac",NotificationManager.IMPORTANCE_LOW);
        channel.setSound(null,null);channel.enableVibration(false);manager.createNotificationChannel(channel);
        session=new MediaSession(this,"MusicFlow remote");
        session.setSessionActivity(PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class).setAction(Intent.ACTION_MAIN).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT));
        session.setCallback(new MediaSession.Callback(){
            @Override public void onPlay(){enqueue("play",null);}
            @Override public void onPause(){enqueue("pause",null);}
            @Override public void onSkipToPrevious(){enqueue("previous",null);}
            @Override public void onSkipToNext(){enqueue("next",null);}
            @Override public void onSeekTo(long ms){if(state!=null&&state.seek)enqueue("seek",Math.max(0,Math.min(ms,state.durationMs))/1000.0);}
            @Override public void onStop(){enqueue("stop",null);}
            @Override public void onCustomAction(String action,android.os.Bundle extras){if(DISMISS.equals(action))dismissRemote();}
        },main);
        volume=new VolumeProvider(VolumeProvider.VOLUME_CONTROL_ABSOLUTE,100,0){
            @Override public void onAdjustVolume(int direction){main.post(()->adjustVolume(direction));}
            @Override public void onSetVolumeTo(int value){main.post(()->{if(canControl()){volumeRequest.set(value);scheduleVolume();}});}
        };
        session.setPlaybackToRemote(volume);
    }

    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null){stopSelf();return START_NOT_STICKY;}
        String action=intent.getAction();
        if(DISMISS.equals(action)){dismissRemote();return START_NOT_STICKY;}
        if("connect".equals(action)){
            String o=intent.getStringExtra("origin"),k=intent.getStringExtra("key");
            try{
                o=Endpoint.normalize(o);
                if(!Endpoint.validKey(k))throw new IllegalArgumentException();
                if(!o.equals(origin)||!k.equals(key)){
                    generation++;if(client!=null)client.close();client=new RemoteClient(o,k);origin=o;key=k;
                    actions.clear();volumeRequest.clear();state=null;busy=false;failures=0;
                    metadataKey="";notificationKey="";lastUiAt=0;pausedAt=0;
                    settleChecks=0;positionGuard.reset();publishedPosition=PlaybackState.PLAYBACK_POSITION_UNKNOWN;
                    artworkKey="";artworkFailed="";albumArt=null;artworkRevision++;
                }
            }catch(RuntimeException e){stopSelf();return START_NOT_STICKY;}
            foregroundUi=true;error="";
            startForeground(NOTICE,notification(),ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            notificationStarted=true;refresh(true);
        }else if(client!=null&&action!=null){enqueue(action,null);}
        else stopSelf();
        return START_NOT_STICKY;
    }
    // Closing the controller is not a playback command. Release the remote
    // volume route without pausing Yandex Music on the Mac.
    private void dismissRemote(){
        if(destroyed)return;
        controlsEnabled=false;session.setActive(false);
        main.removeCallbacks(refreshTask);main.removeCallbacks(drainTask);
        actions.clear();volumeRequest.clear();stopSelf();
    }
    boolean matches(String o,String k){return !destroyed&&origin.equals(o)&&key.equals(k);}
    boolean canControl(){return !destroyed&&controlsEnabled&&error.isEmpty()&&state!=null&&state.online&&state.playbackKnown&&SystemClock.elapsedRealtime()-lastStateAt<90000;}
    void controlsEnabled(boolean enabled){controlsEnabled=enabled;publish();}
    boolean canAdjustVolume(){return canControl()&&state.volume>=0;}
    void visible(boolean visible){foregroundUi=visible;if(visible&&(state==null||SystemClock.elapsedRealtime()-lastStateAt>=4000)){refresh(true);}else scheduleRefresh();}
    void snapshot(String o,String k,JSONObject reply){
        if(!matches(o,k)||busy)return;
        lastUiAt=SystemClock.elapsedRealtime();accept(reply);scheduleRefresh();
    }
    boolean adjustVolumeWithUi(int direction){
        if(!canAdjustVolume()||!session.isActive()||(direction!=AudioManager.ADJUST_RAISE&&direction!=AudioManager.ADJUST_LOWER))return false;
        // The existing VolumeProvider receives the command; Android owns the volume UI.
        try{session.getController().adjustVolume(direction,AudioManager.FLAG_SHOW_UI);return true;}
        catch(RuntimeException e){return adjustVolume(direction);}
    }
    boolean adjustVolume(int direction){
        if(!canAdjustVolume()||(direction!=AudioManager.ADJUST_RAISE&&direction!=AudioManager.ADJUST_LOWER))return false;
        volumeRequest.adjust(direction);scheduleVolume();return true;
    }
    private void scheduleVolume(){main.removeCallbacks(drainTask);main.postDelayed(drainTask,100);}
    private void enqueue(String action,Object value){
        if(destroyed||client==null||actions.size()>=16)return;
        if(!java.util.Arrays.asList("play","pause","toggle","previous","next","seek","stop").contains(action))return;
        actions.add(new Action(action,value));drain();
    }
    private void drain(){
        if(destroyed||busy||client==null)return;
        Action a=actions.poll();
        if(a==null&&volumeRequest.pending()){
            if(!canAdjustVolume()){volumeRequest.clear();return;}
            // Delta is applied to a fresh server volume in the worker, not stale UI state.
            a=new Action("volume",volumeRequest.take());
        }
        if(a==null)return;
        final Action command=a; final int epoch=generation;final RemoteClient connection=client;
        busy=true;main.removeCallbacks(refreshTask);
        worker.execute(()->{
            try{
                JSONObject before=connection.status();RemoteState currentState=new RemoteState(before);
                if(!currentState.online||!currentState.playbackKnown)throw new java.io.IOException("Chrome не подключён");
                String name=command.name;
                if("toggle".equals(name))name=currentState.playing?"pause":"play";
                if("stop".equals(name))name="pause";
                Object value=command.value;
                if(value instanceof VolumeRequest.Change){
                    if(currentState.volume<0)throw new java.io.IOException("Громкость недоступна");
                    value=((VolumeRequest.Change)value).resolve(currentState.volume);
                }
                JSONObject after=connection.command(name,value);
                main.post(()->{
                    if(destroyed||epoch!=generation)return;
                    busy=false;
                    if("next".equals(command.name)||"previous".equals(command.name)||"seek".equals(command.name))settleChecks=2;
                    accept(after,"seek".equals(command.name));
                    if("stop".equals(command.name)){stopSelf();return;}
                    drain();scheduleRefresh();
                });
            }catch(Exception e){main.post(()->{if(!destroyed&&epoch==generation){busy=false;failure(e);actions.clear();volumeRequest.clear();scheduleRefresh();}});}
        });
    }
    private void refresh(boolean force){
        main.removeCallbacks(refreshTask);
        if(destroyed||client==null||busy)return;
        long now=SystemClock.elapsedRealtime();
        if(!force&&settleChecks==0&&foregroundUi&&now-lastUiAt<4000){scheduleRefresh();return;}
        if(!foregroundUi&&state!=null&&!state.playing&&pausedAt>0&&now-pausedAt>300000){stopSelf();return;}
        if(settleChecks>0)settleChecks--;
        final int epoch=generation;final RemoteClient connection=client;busy=true;
        worker.execute(()->{try{
            JSONObject reply=connection.status();
            main.post(()->{if(!destroyed&&epoch==generation){busy=false;accept(reply);drain();scheduleRefresh();}});
        }catch(Exception e){main.post(()->{if(!destroyed&&epoch==generation){busy=false;failure(e);scheduleRefresh();}});}});
    }
    private void scheduleRefresh(){
        main.removeCallbacks(refreshTask);
        if(destroyed||busy)return;
        if(failures>=3&&!foregroundUi){stopSelf();return;}
        android.os.PowerManager power=getSystemService(android.os.PowerManager.class);
        boolean conserve=power.isPowerSaveMode()||power.getCurrentThermalStatus()>=android.os.PowerManager.THERMAL_STATUS_MODERATE;
        long delay=failures>0?Math.min(60000,15000L<<Math.min(failures-1,2)):state!=null&&state.playing?(conserve?30000:15000):60000;
        if(failures==0&&settleChecks>0)delay=settleChecks==2?350:900;
        main.postDelayed(refreshTask,delay);
    }
    private void accept(JSONObject reply){accept(reply,false);}
    private void accept(JSONObject reply,boolean explicitSeek){
        RemoteState next=new RemoteState(reply);
        long now=SystemClock.elapsedRealtime();
        if(next.online&&next.playing)pausedAt=0;else if(pausedAt==0)pausedAt=now;
        state=next;lastStateAt=now;failures=next.online?0:failures+1;error=next.online?"":"Chrome не подключён";
        if(!next.online||!next.playbackKnown){positionGuard.reset();publishedPosition=PlaybackState.PLAYBACK_POSITION_UNKNOWN;settleChecks=0;}
        else{
            String identity=!next.id.isEmpty()?next.id:next.title.isEmpty()?"":next.title+"|"+next.artist;
            publishedPosition=positionGuard.accept(identity,next.durationMs,next.positionMs,next.playing,explicitSeek,now);
            if(positionGuard.startedHold())settleChecks=Math.max(settleChecks,2);
        }
        if(next.volume>=0&&!volumeRequest.pending()&&volume.getCurrentVolume()!=next.volume)volume.setCurrentVolume(next.volume);
        String cover=next.online&&next.playbackKnown&&Endpoint.validArtworkKey(next.cover)?next.cover:"";
        if(!cover.equals(artworkKey)){
            artworkKey=cover;albumArt=artwork.cached(origin,cover);artworkFailed="";artworkRevision++;
        }
        updateMetadata();
        requestArtwork();
        publish();
    }
    private void updateMetadata(){
        if(state==null)return;
        String identity=new org.json.JSONArray().put(state.id).put(state.title).put(state.artist).put(state.durationMs).put(artworkKey).put(artworkRevision).toString();
        if(identity.equals(metadataKey))return;
        metadataKey=identity;
        MediaMetadata.Builder metadata=new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE,state.title.isEmpty()?"MusicFlow":state.title)
            .putString(MediaMetadata.METADATA_KEY_ARTIST,state.artist).putString(MediaMetadata.METADATA_KEY_DISPLAY_SUBTITLE,"На Mac");
        if(state.durationMs>0)metadata.putLong(MediaMetadata.METADATA_KEY_DURATION,state.durationMs);
        if(albumArt!=null)metadata.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART,albumArt);
        session.setMetadata(metadata.build());
    }
    private void requestArtwork(){
        if(destroyed||artworkBusy||artworkKey.isEmpty()||albumArt!=null||!error.isEmpty())return;
        if(artworkKey.equals(artworkFailed)&&SystemClock.elapsedRealtime()<artworkRetryAt)return;
        final String wanted=artworkKey;final int epoch=generation;artworkBusy=true;
        artwork.load(origin,key,wanted,bitmap->main.post(()->{
            artworkBusy=false;if(destroyed)return;
            if(epoch==generation&&wanted.equals(artworkKey)){
                if(bitmap!=null){albumArt=bitmap;artworkRevision++;updateMetadata();publish();}
                else{artworkFailed=wanted;artworkRetryAt=SystemClock.elapsedRealtime()+15000;}
            }
            requestArtwork();
        }));
    }
    private void failure(Exception e){failures++;error=e.getMessage()==null?"Нет связи с Mac":e.getMessage();publish();}
    private void publish(){
        boolean connected=error.isEmpty()&&state!=null&&state.online&&state.playbackKnown;
        long actions=PlaybackState.ACTION_PLAY|PlaybackState.ACTION_PAUSE|PlaybackState.ACTION_PLAY_PAUSE|PlaybackState.ACTION_SKIP_TO_PREVIOUS|PlaybackState.ACTION_SKIP_TO_NEXT|PlaybackState.ACTION_STOP;
        if(connected&&state.seek)actions|=PlaybackState.ACTION_SEEK_TO;
        PlaybackState.Builder p=new PlaybackState.Builder().setActions(connected?actions:0)
            .setState(!connected?PlaybackState.STATE_ERROR:state.playing?PlaybackState.STATE_PLAYING:PlaybackState.STATE_PAUSED,
                connected?publishedPosition:PlaybackState.PLAYBACK_POSITION_UNKNOWN,connected&&state.playing?1f:0f,lastStateAt);
        if(connected&&controlsEnabled)p.addCustomAction(new PlaybackState.CustomAction.Builder(DISMISS,"Закрыть пульт",android.R.drawable.ic_menu_close_clear_cancel).build());
        if(!connected)p.setErrorMessage(error.isEmpty()?"Chrome не подключён":error);
        session.setPlaybackState(p.build());session.setActive(connected&&controlsEnabled);
        String notice=new org.json.JSONArray().put(metadataKey).put(error).put(connected&&state.playing).toString();
        if(notificationStarted&&!notice.equals(notificationKey)){
            notificationKey=notice;getSystemService(NotificationManager.class).notify(NOTICE,notification());
        }
    }
    private PendingIntent intent(String action){return PendingIntent.getService(this,action.hashCode(),new Intent(this,RemotePlaybackService.class).setAction(action),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);}
    private Notification notification(){
        boolean playing=state!=null&&state.playing;
        Notification.Builder builder=new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.ic_notification_music)
            .setContentTitle(state==null||state.title.isEmpty()?"MusicFlow":state.title)
            .setContentText(!error.isEmpty()?error:state==null?"Подключение к Mac…":state.artist+" · На Mac")
            .setContentIntent(session.getController().getSessionActivity()).setDeleteIntent(intent(DISMISS))
            .setOnlyAlertOnce(true).setShowWhen(false).setVisibility(Notification.VISIBILITY_PUBLIC)
            .addAction(new Notification.Action.Builder(android.R.drawable.ic_media_previous,"Предыдущий",intent("previous")).build())
            .addAction(new Notification.Action.Builder(playing?android.R.drawable.ic_media_pause:android.R.drawable.ic_media_play,playing?"Пауза":"Воспроизвести",intent(playing?"pause":"play")).build())
            .addAction(new Notification.Action.Builder(android.R.drawable.ic_media_next,"Следующий",intent("next")).build())
            .addAction(new Notification.Action.Builder(android.R.drawable.ic_menu_close_clear_cancel,"Закрыть пульт",intent(DISMISS)).build())
            .setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken()).setShowActionsInCompactView(0,1,2));
        if(albumArt!=null)builder.setLargeIcon(albumArt);
        return builder.build();
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onDestroy(){
        destroyed=true;generation++;main.removeCallbacksAndMessages(null);actions.clear();volumeRequest.clear();
        if(client!=null)client.close();worker.shutdownNow();artwork.close();session.setActive(false);session.release();
        stopForeground(STOP_FOREGROUND_REMOVE);if(current==this)current=null;super.onDestroy();
    }
}
