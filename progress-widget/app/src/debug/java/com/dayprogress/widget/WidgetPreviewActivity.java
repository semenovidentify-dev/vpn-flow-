package com.dayprogress.widget;
import android.app.Activity;import android.os.Bundle;import android.view.Gravity;import android.view.View;import android.widget.*;
public class WidgetPreviewActivity extends Activity {
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().setStatusBarColor(0xffF4F0EA);getWindow().setNavigationBarColor(0xffF4F0EA);
 LinearLayout base=new LinearLayout(this);base.setOrientation(LinearLayout.VERTICAL);base.setGravity(Gravity.CENTER_HORIZONTAL);base.setPadding(dp(20),dp(26),dp(20),dp(20));base.setBackgroundColor(0xffF4F0EA);
 label(base,"Android • реальная вёрстка",18);label(base,"2 × 1 · тестовые данные",14);add(base);setContentView(base);}
 void label(LinearLayout root,String text,int size){TextView v=new TextView(this);v.setText(text);v.setTextSize(size);v.setTextColor(0xff54321A);v.setGravity(Gravity.CENTER);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.setMargins(0,dp(14),0,dp(12));root.addView(v,lp);}
 void add(LinearLayout root){RemoteViews r=new RemoteViews(getPackageName(),R.layout.progress_widget);r.setTextViewText(R.id.dayCount,ProgressWidget.metric("1","день",false));r.setTextViewText(R.id.moneyCount,ProgressWidget.metric("2 000","руб",false));
 FrameLayout host=new FrameLayout(this);LinearLayout.LayoutParams hp=new LinearLayout.LayoutParams(dp(160),dp(72));root.addView(host,hp);View rendered=r.apply(this,host);host.addView(rendered,new FrameLayout.LayoutParams(-1,-1));}
}