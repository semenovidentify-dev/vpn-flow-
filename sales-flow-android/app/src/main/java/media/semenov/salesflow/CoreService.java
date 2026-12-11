package media.semenov.salesflow;
import android.app.*;
import android.content.*;
import android.os.*;
import android.util.Log;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.File;
public class CoreService extends Service {
    private Thread worker;
    @Override public int onStartCommand(Intent intent,int flags,int id) {
        NotificationManager nm=getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("salesflow","Sales Flow",NotificationManager.IMPORTANCE_LOW));
        PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        startForeground(1,new Notification.Builder(this,"salesflow").setSmallIcon(android.R.drawable.stat_notify_sync).setContentTitle("Sales Flow").setContentText("Локальная служба запущена").setContentIntent(open).build());
        if(worker==null || !worker.isAlive()) {
            worker=new Thread(() -> {
                try {
                    if(!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                    Python.getInstance().getModule("native_entry").callAttr("run",new File(getFilesDir(),"salesflow").getAbsolutePath());
                } catch(Throwable ex) { Log.e("SalesFlow","Core failed: "+ex.getClass().getSimpleName()); }
                finally { stopSelf(); }
            },"SalesFlowCore");
            worker.start();
        }
        return START_NOT_STICKY;
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
