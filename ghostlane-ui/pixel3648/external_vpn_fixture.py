#!/usr/bin/env python3
"""Disposable no-route external VPN proof fixture. No INTERNET permission."""
from pathlib import Path
import os,subprocess as sp
p=Path("external-vpn-fixture").resolve();p.mkdir(exist_ok=True)
src=p/"src/test/obhodus/external348";src.mkdir(parents=True,exist_ok=True)
(p/"AndroidManifest.xml").write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="test.obhodus.external348">
<uses-sdk android:minSdkVersion="33" android:targetSdkVersion="35"/>
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>
<uses-permission android:name="android.permission.FOREGROUND_SERVICE"/>
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED"/>
<uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>
<application android:label="External test VPN" android:theme="@android:style/Theme.Material.Light.NoActionBar">
 <activity android:name=".Fixture" android:exported="true" android:launchMode="singleTop"/>
 <service android:name=".ExternalVpn" android:exported="true" android:permission="android.permission.BIND_VPN_SERVICE" android:foregroundServiceType="systemExempted">
  <intent-filter><action android:name="android.net.VpnService"/></intent-filter>
 </service>
</application></manifest>''')
(src/"Fixture.java").write_text('''package test.obhodus.external348;
import android.app.*;
import android.content.*;
import android.net.*;
import android.os.*;
import android.util.Log;
import android.widget.*;
public class Fixture extends Activity {
 public void onCreate(Bundle b){super.onCreate(b);TextView t=new TextView(this);t.setText("External no-route VPN fixture");setContentView(t);handle(getIntent());}
 @Override public void onNewIntent(Intent i){super.onNewIntent(i);setIntent(i);handle(i);}
 void handle(Intent i){
  ConnectivityManager cm=getSystemService(ConnectivityManager.class);
  Network active=cm.getActiveNetwork();
  NetworkCapabilities caps=active==null?null:cm.getNetworkCapabilities(active);
  boolean wifi=caps!=null&&caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)&&caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
  Log.i("External348","PHYSICAL_WIFI_VALIDATED="+wifi+" ACTIVE="+caps);
  Log.i("External348","FIXTURE_TUN_OPEN="+ExternalVpn.open());
  if(i.getBooleanExtra("start",false)){
   Intent prep=VpnService.prepare(this);
   if(prep==null)startVpn();else startActivityForResult(prep,42);
  }
 }
 void startVpn(){startForegroundService(new Intent(this,ExternalVpn.class));}
 @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==42&&result==RESULT_OK) startVpn();}
}''')
(src/"ExternalVpn.java").write_text('''package test.obhodus.external348;
import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.net.VpnService;
import android.os.*;
import android.util.Log;
public class ExternalVpn extends VpnService {
 static ParcelFileDescriptor tun;
 static boolean open(){return tun!=null&&tun.getFileDescriptor().valid();}
 @Override public int onStartCommand(Intent intent,int flags,int id){
  NotificationManager nm=getSystemService(NotificationManager.class);
  nm.createNotificationChannel(new NotificationChannel("fixture","External VPN fixture",NotificationManager.IMPORTANCE_LOW));
  startForeground(1,new Notification.Builder(this,"fixture").setSmallIcon(android.R.drawable.ic_lock_lock).setContentTitle("External no-route VPN").build(),ServiceInfo.FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED);
  try{if(tun==null)tun=new Builder().setSession("External no-route fixture").addAddress("198.18.0.1",32).establish();Log.i("External348","FIXTURE_ESTABLISHED="+open()+" pid="+android.os.Process.myPid());}
  catch(Exception e){Log.e("External348","FIXTURE_ESTABLISH_FAILED",e);}
  return START_NOT_STICKY;
 }
 void close(){try{if(tun!=null)tun.close();}catch(Exception ignored){}tun=null;}
 @Override public void onRevoke(){Log.i("External348","FIXTURE_REVOKED");close();super.onRevoke();}
 @Override public void onDestroy(){Log.i("External348","FIXTURE_DESTROY");close();super.onDestroy();}
}''')
sdk=Path(os.environ["ANDROID_HOME"]);tools=sdk/"build-tools/35.0.0";jar=sdk/"platforms/android-35/android.jar"
(p/"classes").mkdir(exist_ok=True);(p/"dex").mkdir(exist_ok=True)
def cmd(*x,**kw):sp.run([str(x0) for x0 in x],check=True,**kw)
cmd("javac","-source","17","-target","17","-cp",jar,"-d",p/"classes",*[str(x) for x in src.glob("*.java")])
cmd(tools/"d8","--min-api","33","--lib",jar,"--output",p/"dex",*[str(x) for x in (p/"classes").rglob("*.class")])
cmd(tools/"aapt","package","-f","-M",p/"AndroidManifest.xml","-I",jar,"-F",p/"unsigned.apk")
cmd(tools/"aapt","add",p/"unsigned.apk","classes.dex",cwd=p/"dex")
cmd(tools/"zipalign","-f","4",p/"unsigned.apk",p/"aligned.apk")
cmd("keytool","-genkeypair","-noprompt","-keystore",p/"fixture.jks","-storepass","externalfixture348","-keypass","externalfixture348","-alias","fixture","-keyalg","RSA","-keysize","2048","-validity","1","-dname","CN=External CI Fixture")
cmd(tools/"apksigner","sign","--ks",p/"fixture.jks","--ks-pass","pass:externalfixture348","--out",p/"fixture.apk",p/"aligned.apk")
print("EXTERNAL_FIXTURE_BUILT",p/"fixture.apk")
