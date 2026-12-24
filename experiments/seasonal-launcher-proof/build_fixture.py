#!/usr/bin/env python3
"""Isolated test APK, no Internet/real VPN connection and no production sources."""
from pathlib import Path
import os,subprocess as sp
p=Path("seasonal-proof-build").resolve(); p.mkdir(exist_ok=True)
src=p/"src/test/obhodus/seasonal";src.mkdir(parents=True,exist_ok=True)
res=p/"res/drawable";res.mkdir(parents=True,exist_ok=True)
manifest='''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.seasonal">
<uses-sdk android:minSdkVersion="33" android:targetSdkVersion="35"/>
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED"/>
<uses-permission android:name="android.permission.FOREGROUND_SERVICE"/>
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED"/>
<uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>
<application android:label="Seasonal Proof" android:icon="@drawable/normal" android:theme="@android:style/Theme.Material.Light.NoActionBar">
 <activity android:name=".Main" android:exported="true" android:launchMode="singleTop"/>
 <activity android:name=".Entry" android:exported="false" android:theme="@android:style/Theme.NoDisplay" android:taskAffinity="test.obhodus.seasonal.launcher" android:noHistory="true" android:excludeFromRecents="true"/>
 <activity-alias android:name=".Normal" android:targetActivity=".Entry" android:enabled="true" android:exported="true" android:label="Seasonal Proof" android:icon="@drawable/normal">
  <intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
 </activity-alias>
 <activity-alias android:name=".Holiday" android:targetActivity=".Entry" android:enabled="false" android:exported="true" android:label="Seasonal Proof" android:icon="@drawable/holiday">
  <intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
 </activity-alias>
 <receiver android:name=".Control" android:exported="true"/>
 <receiver android:name=".Cutoff" android:exported="false" android:directBootAware="true">
  <intent-filter><action android:name="android.intent.action.BOOT_COMPLETED"/><action android:name="android.intent.action.LOCKED_BOOT_COMPLETED"/></intent-filter>
 </receiver>
 <service android:name=".FixtureVpn" android:exported="true" android:permission="android.permission.BIND_VPN_SERVICE" android:foregroundServiceType="systemExempted">
  <intent-filter><action android:name="android.net.VpnService"/></intent-filter>
 </service>
</application></manifest>'''
(p/"AndroidManifest.xml").write_text(manifest)
for name,color in [("normal","#C6FF4D"),("holiday","#C92132")]:
    (res/(name+".xml")).write_text(f'''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
        <path android:fillColor="{color}" android:pathData="M0 0 H108 V108 H0 Z"/>
        <path android:fillColor="#111318" android:pathData="M21 65 Q21 53 38 51 L43 33 54 46 65 33 70 51 Q87 53 87 65 Q87 77 54 77 Q21 77 21 65Z"/>
        <path android:fillColor="#FFFFFF" android:pathData="M39 65 L44 43 54 51 64 43 69 65 Q54 72 39 65Z"/>
    </vector>''')
(src/"Entry.java").write_text('''package test.obhodus.seasonal;
import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
public class Entry extends Activity {
 @Override public void onCreate(Bundle b) {super.onCreate(b);
  Log.i("SeasonalProof","ENTRY_FORWARD "+getComponentName().flattenToShortString());
  // Stable Main has the package task affinity. The launcher proxy has an
  // isolated task affinity so disabling its alias cannot remove Main's task.
  startActivity(new Intent(this,Main.class).setAction(Intent.ACTION_MAIN)
      .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP));
  finish();
 }
}''')
(src/"Cutoff.java").write_text('''package test.obhodus.seasonal;
import android.content.*;
import android.util.Log;
public class Cutoff extends BroadcastReceiver {
 @Override public void onReceive(Context c,Intent i) {
  // A delayed BOOT_COMPLETED can arrive at first launch after force-stop.
  // Never disable an alias in this boot/start race: only restore the one shot.
  boolean unlocked=c.getSystemService(android.os.UserManager.class).isUserUnlocked();
  if(Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())||Intent.ACTION_LOCKED_BOOT_COMPLETED.equals(i.getAction())){
    Log.i("SeasonalProof","BOOT_SCHEDULE "+Control.now(c)+" reason="+i.getAction()+" unlocked="+unlocked);
    // Never switch launcher aliases while the user is locked; the launcher database
    // is credential protected. Schedule upcoming cutoff, or let unlocked boot handle overdue.
    if(unlocked||Control.holiday(c))Control.schedule(c,true);
  } else if(unlocked) Control.reconcile(c,"actual_cutoff_event");
  else Log.i("SeasonalProof","CUTOFF_WAIT_FOR_UNLOCK");
 }
}''')
(src/"Main.java").write_text('''package test.obhodus.seasonal;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.drawable.Icon;
import android.net.VpnService;
import android.os.*;
import android.util.Log;
import android.widget.*;
import java.util.*;

public class Main extends Activity {
 public void onCreate(Bundle b) {super.onCreate(b);
  Log.i("SeasonalProof","ACTIVITY_CREATE pid="+android.os.Process.myPid()+" component="+getComponentName().flattenToShortString());
  Control.reconcile(this,"activity_start");
  LinearLayout layout=new LinearLayout(this); layout.setOrientation(1);
  TextView info=new TextView(this);info.setText("Seasonal Proof: isolated launcher test"); layout.addView(info);
  Button vpn=new Button(this);vpn.setText("Start isolated VPN");vpn.setOnClickListener(v->{Intent i=VpnService.prepare(this);if(i==null)startVpn();else startActivityForResult(i,42);});layout.addView(vpn);
  Button pin=new Button(this);pin.setText("Pin stable test shortcut");pin.setOnClickListener(v->{
   ShortcutManager sm=getSystemService(ShortcutManager.class);
   ShortcutInfo si=Control.shortcut(this);
   boolean ok=sm.requestPinShortcut(si,null);Log.i("SeasonalProof","PIN_REQUEST="+ok);
  });layout.addView(pin);
  setContentView(layout);
 }
 void startVpn(){startForegroundService(new Intent(this,FixtureVpn.class));}
 protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==42&&result==RESULT_OK)startVpn();}
}''')
(src/"Control.java").write_text('''package test.obhodus.seasonal;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.drawable.Icon;
import android.util.Log;
import java.time.*;
import java.util.*;

public class Control extends BroadcastReceiver {
 static final String TAG="SeasonalProof";
 static final String PKG="test.obhodus.seasonal";
 static final LocalDate CUTOFF=LocalDate.of(2027,1,10);
 static final String PREF="proof";
 static LocalDate now(Context c) {
  String date=c.createDeviceProtectedStorageContext().getSharedPreferences(PREF,0).getString("inject",null);
  return date==null?LocalDate.now():LocalDate.parse(date);
 }
 static boolean holiday(Context c){return now(c).isBefore(CUTOFF);}
 static ShortcutInfo shortcut(Context c){
  return new ShortcutInfo.Builder(c,"stable-proof").setShortLabel("Stable Proof").setLongLabel("Stable Proof")
   .setIcon(Icon.createWithResource(c,holiday(c)?R.drawable.holiday:R.drawable.normal))
   .setIntent(new Intent(c,Main.class).setAction(Intent.ACTION_VIEW)).build();
 }
 static void schedule(Context c,boolean boot){
  AlarmManager alarms=c.getSystemService(AlarmManager.class);
  PendingIntent alarm=PendingIntent.getBroadcast(c,10,new Intent(c,Cutoff.class).setAction("proof.cutoff"),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  alarms.cancel(alarm);
  if(holiday(c)||boot) {
   long realCutoff=CUTOFF.atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli();
   long when=Math.max(realCutoff,System.currentTimeMillis()+60000L);
   alarms.set(AlarmManager.RTC,when,alarm);
   Log.i(TAG,"ONE_SHOT_RTC="+when);
  }
 }
 static void reconcile(Context c,String why){
  PackageManager pm=c.getPackageManager();
  boolean change=holiday(c);
  ComponentName normal=new ComponentName(PKG,PKG+".Normal"), festive=new ComponentName(PKG,PKG+".Holiday");
  int wantNormal=change?PackageManager.COMPONENT_ENABLED_STATE_DISABLED:PackageManager.COMPONENT_ENABLED_STATE_ENABLED;
  int wantHoliday=change?PackageManager.COMPONENT_ENABLED_STATE_ENABLED:PackageManager.COMPONENT_ENABLED_STATE_DISABLED;
  if(pm.getComponentEnabledSetting(normal)!=wantNormal || pm.getComponentEnabledSetting(festive)!=wantHoliday){
   pm.setComponentEnabledSettings(List.of(
    new PackageManager.ComponentEnabledSetting(normal,wantNormal,PackageManager.DONT_KILL_APP),
    new PackageManager.ComponentEnabledSetting(festive,wantHoliday,PackageManager.DONT_KILL_APP)));
  }
  ShortcutManager sm=c.getSystemService(ShortcutManager.class);
  if(sm.getPinnedShortcuts().stream().anyMatch(x->x.getId().equals("stable-proof"))){
   boolean ok=sm.updateShortcuts(List.of(shortcut(c)));Log.i(TAG,"UPDATE_PINNED="+ok);
  }
  ComponentName cutoffReceiver=new ComponentName(PKG,PKG+".Cutoff");
  int wantReceiver=change?PackageManager.COMPONENT_ENABLED_STATE_ENABLED:PackageManager.COMPONENT_ENABLED_STATE_DISABLED;
  if(pm.getComponentEnabledSetting(cutoffReceiver)!=wantReceiver)
   pm.setComponentEnabledSetting(cutoffReceiver,wantReceiver,PackageManager.DONT_KILL_APP);
  schedule(c,false);
  Log.i(TAG,"CUTOFF_RECEIVER="+(change?"enabled":"disabled"));
  Intent launcher=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setPackage(PKG);
  List<ResolveInfo> enabled=pm.queryIntentActivities(launcher,0);
  Log.i(TAG,"RECONCILE date="+now(c)+" reason="+why+" pid="+android.os.Process.myPid()+" mode="+(change?"holiday":"normal")+" enabled="+enabled.size()+" component="+(enabled.isEmpty()?"none":enabled.get(0).activityInfo.name));
 }
 @Override public void onReceive(Context c,Intent i){
  if(i.hasExtra("date"))c.createDeviceProtectedStorageContext().getSharedPreferences(PREF,0).edit().putString("inject",i.getStringExtra("date")).commit();
  if("proof.store".equals(i.getAction())) { Log.i(TAG,"TEST_STORED_DATE="+now(c)); return; }
  if("proof.state".equals(i.getAction())){
    Log.i(TAG,"STATE pid="+android.os.Process.myPid()+" TUN_OPEN="+FixtureVpn.open()+" receiver="+c.getPackageManager().getComponentEnabledSetting(new ComponentName(PKG,PKG+".Cutoff")));return;
  }
  if("proof.alarm".equals(i.getAction())) Log.i(TAG,"TEST_ALARM_CALLBACK");
  reconcile(c,i.getAction());
 }
}''')
(src/"FixtureVpn.java").write_text('''package test.obhodus.seasonal;
import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.net.VpnService;
import android.os.*;
import android.util.Log;
public class FixtureVpn extends VpnService {
 static ParcelFileDescriptor tun;
 static boolean open(){return tun!=null&&tun.getFileDescriptor().valid();}
 @Override public int onStartCommand(Intent intent,int flags,int id){
  NotificationManager nm=getSystemService(NotificationManager.class);
  nm.createNotificationChannel(new NotificationChannel("fixture","Isolated VPN fixture",NotificationManager.IMPORTANCE_LOW));
  Notification n=new Notification.Builder(this,"fixture").setSmallIcon(android.R.drawable.ic_lock_lock).setContentTitle("Isolated VPN fixture").build();
  startForeground(1,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED);
  try{if(tun==null)tun=new Builder().setSession("Isolated no routes").addAddress("10.231.0.1",32).establish();Log.i("SeasonalProof","TUN_OPEN="+open()+" pid="+android.os.Process.myPid());}
  catch(Exception e){Log.e("SeasonalProof","TUN_FAILED",e);}
  return START_NOT_STICKY;
 }
 void close(){try{if(tun!=null)tun.close();}catch(Exception ignored){}tun=null;}
 @Override public void onRevoke(){Log.i("SeasonalProof","TUN_REVOKED");close();super.onRevoke();}
 @Override public void onDestroy(){Log.i("SeasonalProof","SERVICE_DESTROY");close();super.onDestroy();}
}''')
sdk=Path(os.environ["ANDROID_HOME"]);tools=sdk/"build-tools/35.0.0";jar=sdk/"platforms/android-35/android.jar"
(p/"classes").mkdir(exist_ok=True);(p/"dex").mkdir(exist_ok=True);(p/"generated").mkdir(exist_ok=True)
def cmd(*x,**kw):sp.run([str(x0) for x0 in x],check=True,**kw)
cmd(tools/"aapt","package","-f","-m","-J",p/"generated","-M",p/"AndroidManifest.xml","-S",p/"res","-I",jar)
sources=[str(x) for x in src.glob("*.java")]+[str(x) for x in (p/"generated").rglob("*.java")]
cmd("javac","-source","17","-target","17","-cp",jar,"-d",p/"classes",*sources)
cmd(tools/"d8","--min-api","33","--lib",jar,"--output",p/"dex",*[str(x) for x in (p/"classes").rglob("*.class")])
cmd(tools/"aapt","package","-f","-M",p/"AndroidManifest.xml","-S",p/"res","-I",jar,"-F",p/"unsigned.apk")
cmd(tools/"aapt","add",p/"unsigned.apk","classes.dex",cwd=p/"dex")
cmd(tools/"zipalign","-f","4",p/"unsigned.apk",p/"aligned.apk")
cmd("keytool","-genkeypair","-noprompt","-keystore",p/"fixture.jks","-storepass","fixtureproof","-keypass","fixtureproof","-alias","fixture","-keyalg","RSA","-keysize","2048","-validity","1","-dname","CN=Isolated CI Fixture")
cmd(tools/"apksigner","sign","--ks",p/"fixture.jks","--ks-pass","pass:fixtureproof","--out",p/"fixture.apk",p/"aligned.apk")
print("ISOLATED_FIXTURE_BUILT",p/"fixture.apk")
