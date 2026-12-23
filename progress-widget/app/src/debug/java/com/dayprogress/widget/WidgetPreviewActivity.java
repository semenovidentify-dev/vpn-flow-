package com.dayprogress.widget;
import android.app.Activity;import android.os.Bundle;import android.graphics.Color;import android.view.Gravity;import android.view.View;import android.widget.*;
public class WidgetPreviewActivity extends Activity {
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().setStatusBarColor(0xff472117);getWindow().setNavigationBarColor(0xff472117);
 LinearLayout base=new LinearLayout(this);base.setOrientation(LinearLayout.VERTICAL);base.setGravity(Gravity.CENTER_HORIZONTAL);base.setPadding(dp(20),dp(26),dp(20),dp(20));base.setBackgroundColor(0xff472117);
 label(base,"Android • реальная вёрстка",18);add(base,false);add(base,true);setContentView(base);}
 void label(LinearLayout root,String text,int size){TextView v=new TextView(this);v.setText(text);v.setTextSize(size);v.setTextColor(0xffffebd3);v.setGravity(Gravity.CENTER);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.setMargins(0,dp(14),0,dp(12));root.addView(v,lp);}
 void add(LinearLayout root,boolean tall){label(root,tall?"2 × 2":"2 × 1",15);RemoteViews r=new RemoteViews(getPackageName(),tall?R.layout.progress_widget_tall:R.layout.progress_widget);r.setTextViewText(R.id.dayCount,tall?"0":"0 дней");r.setTextViewText(R.id.moneyCount,"0 руб.");FrameLayout host=new FrameLayout(this);LinearLayout.LayoutParams hp=new LinearLayout.LayoutParams(dp(160),dp(tall?153:72));root.addView(host,hp);View rendered=r.apply(this,host);host.addView(rendered,new FrameLayout.LayoutParams(-1,-1));}
}