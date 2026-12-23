package com.dayprogress.widget;
import android.app.Activity;import android.content.Intent;import android.os.Bundle;
/** Internal click trampoline. No credential data in launch intent. */
public class OpenTrackerActivity extends Activity {
 @Override public void onCreate(Bundle state){super.onCreate(state);try{
 if(!Config.base(this).isEmpty()){ProgressWidget.requestRefresh(this);startActivity(ProgressWidget.trackerIntent(this));}
 else startActivity(new Intent(this,MainActivity.class));
 }catch(RuntimeException ignored){}finally{finish();}}
}
