package com.dayprogress.widget;
import android.text.SpannableStringBuilder;import android.text.Spanned;import android.text.style.RelativeSizeSpan;import android.text.style.StyleSpan;import android.graphics.Typeface;import android.app.*;import android.appwidget.*;import android.content.*;import android.net.Uri;import android.widget.RemoteViews;import org.json.JSONObject;import java.net.*;import java.io.*;import java.text.NumberFormat;import java.util.Locale;
public class ProgressWidget extends AppWidgetProvider{
 static final String REFRESH="com.dayprogress.widget.REFRESH";
 static final java.util.concurrent.ExecutorService EXEC=java.util.concurrent.Executors.newSingleThreadExecutor();
 static final java.util.concurrent.atomic.AtomicBoolean RUNNING=new java.util.concurrent.atomic.AtomicBoolean();
 static final java.util.concurrent.atomic.AtomicBoolean PENDING=new java.util.concurrent.atomic.AtomicBoolean();
 static void requestRefresh(Context c){c.sendBroadcast(new Intent(c,ProgressWidget.class).setAction(REFRESH));}
 static void refresh(Context c,Runnable finish){Context ctx=c.getApplicationContext();
 if(!RUNNING.compareAndSet(false,true)){PENDING.set(true);if(finish!=null)finish.run();return;}
 EXEC.execute(()->{Config.Connection s=null;long revision=Config.prefs(ctx).getLong("revision",0);try{
 s=Config.snapshot(ctx);if(s.base.isEmpty())return;if(s.token.isEmpty()){Config.failure(ctx,s);return;}
 HttpURLConnection h=(HttpURLConnection)new URL(s.base+"/api/progress").openConnection();
 h.setConnectTimeout(3500);h.setReadTimeout(3500);h.setRequestMethod("GET");h.setInstanceFollowRedirects(false);h.setUseCaches(false);
 h.setRequestProperty("Accept","application/json");h.setRequestProperty("Cache-Control","no-cache");h.setRequestProperty("OAI-Sites-Authorization","Bearer "+s.token);
 long deadline=android.os.SystemClock.elapsedRealtime()+7500;
 try{if(h.getResponseCode()!=200)throw new IOException("HTTP");ByteArrayOutputStream b=new ByteArrayOutputStream();
 try(InputStream in=h.getInputStream()){byte[] buf=new byte[4096];int n;while((n=in.read(buf))!=-1){
 if(android.os.SystemClock.elapsedRealtime()>deadline||b.size()+n>100000)throw new IOException("size/time");b.write(buf,0,n);}}
 JSONObject j=new JSONObject(b.toString("UTF-8"));int days=j.getInt("days");long money=j.getLong("savings");
 if(days<0||money<0)throw new IOException("bad data");Config.success(ctx,s,days,money);
 }finally{h.disconnect();}
 }catch(Exception e){if(s!=null)Config.failure(ctx,s);else Config.failureRevision(ctx,revision);}finally{RUNNING.set(false);render(ctx);if(finish!=null)finish.run();if(PENDING.getAndSet(false))requestRefresh(ctx);}});}
 static void render(Context c){AppWidgetManager m=AppWidgetManager.getInstance(c);int[] ids=m.getAppWidgetIds(new ComponentName(c,ProgressWidget.class));SharedPreferences p=Config.prefs(c);boolean ok=p.contains("updated"),configured=!Config.base(c).isEmpty();for(int id:ids){boolean tall=m.getAppWidgetOptions(id).getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,50)>=105;RemoteViews v=new RemoteViews(c.getPackageName(),tall?R.layout.progress_widget_tall:R.layout.progress_widget);NumberFormat nf=NumberFormat.getIntegerInstance(new Locale("ru","RU"));v.setTextViewText(R.id.dayCount,metric(ok?nf.format(p.getInt("days",0)):"—",ok?dayWord(p.getInt("days",0)).trim():"дней",false));v.setTextViewText(R.id.moneyCount,metric(ok?nf.format(p.getLong("money",0)):"—","руб",false));Intent target=configured?new Intent(c,OpenTrackerActivity.class):new Intent(c,MainActivity.class);PendingIntent open=PendingIntent.getActivity(c,id,target,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);v.setOnClickPendingIntent(R.id.avatar,open);v.setOnClickPendingIntent(R.id.widgetRoot,open);if(configured){Intent reload=new Intent(c,ProgressWidget.class).setAction(REFRESH);PendingIntent refresh=PendingIntent.getBroadcast(c,id,reload,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);v.setOnClickPendingIntent(R.id.dayCount,refresh);v.setOnClickPendingIntent(R.id.moneyCount,refresh);}else{v.setOnClickPendingIntent(R.id.dayCount,open);v.setOnClickPendingIntent(R.id.moneyCount,open);}long updated=p.getLong("updated",0);boolean failed=p.contains("error");
 String when=updated<=0?"нет":new java.text.SimpleDateFormat("HH:mm",new Locale("ru","RU")).format(new java.util.Date(updated));
 if(failed&&configured){v.setTextViewText(R.id.moneyCount,metric(ok?nf.format(p.getLong("money",0)):"—","руб",true));v.setTextColor(R.id.moneyCount,0xFF9A4D28);}
 else v.setTextColor(R.id.moneyCount,0xFF54321A);
 v.setContentDescription(R.id.moneyCount,(ok?nf.format(p.getLong("money",0))+" рублей. ":"Нет данных. ")+(failed?"Не удалось обновить. ":"")+"Последнее обновление "+when+". Нажмите для обновления.");
 v.setContentDescription(R.id.dayCount,(ok?nf.format(p.getInt("days",0))+dayWord(p.getInt("days",0)):"Нет данных")+". Нажмите для обновления.");
 v.setContentDescription(R.id.avatar,configured?"Открыть трекер":"Открыть настройки");m.updateAppWidget(id,v);}}
 static Intent trackerIntent(Context c){Uri uri=Uri.parse(Config.base(c)+"/");Intent web=new Intent(Intent.ACTION_VIEW,uri).addCategory(Intent.CATEGORY_BROWSABLE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);try{android.content.pm.PackageManager pm=c.getPackageManager();for(android.content.pm.ResolveInfo ri:pm.queryIntentActivities(web,0)){String pkg=ri.activityInfo.packageName;if(pkg!=null&&pkg.startsWith("org.chromium.webapk.")){Intent target=new Intent(web).setPackage(pkg);return target;}}}catch(Exception ignored){}return web;}
 static CharSequence metric(String number,String unit,boolean failed){
 SpannableStringBuilder b=new SpannableStringBuilder(number);
 b.setSpan(new StyleSpan(Typeface.BOLD),0,number.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
 b.append(" ");int start=b.length();b.append(unit);if(failed)b.append(" ↻");
 b.setSpan(new RelativeSizeSpan(.65f),start,b.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
 return b;
 }
 static String dayWord(int n){int a=n%10,b=n%100;return a==1&&b!=11?" день":a>=2&&a<=4&&(b<12||b>14)?" дня":" дней";}
 @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,android.os.Bundle options){render(c);}
 @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids){render(c);PendingResult result=goAsync();refresh(c,result::finish);}
 @Override public void onReceive(Context c,Intent i){if(REFRESH.equals(i.getAction())){PendingResult p=goAsync();refresh(c,p::finish);}else super.onReceive(c,i);}
}