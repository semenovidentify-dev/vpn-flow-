package media.musicflow.remote;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.WindowInsets;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebResourceError;
import android.webkit.WebSettings;
import java.io.ByteArrayInputStream;

public final class MainActivity extends Activity {
    private static final int REQUEST_LAN=21;
    private static final String LAN="android.permission.ACCESS_LOCAL_NETWORK";
    private WebView web;
    private SharedPreferences prefs;
    private volatile String origin="";
    private String key="";
    private boolean errorShown=false;
    private AlertDialog pairing, recovery;
    private TextView pairingStatus;
    private android.widget.Button pairingButton;
    private EditText pairingAddress;
    private boolean connecting=false;
    private boolean stopped=false;
    private boolean timersPaused=false;
    private android.webkit.WebMessagePort nativePort;
    private final java.util.Set<Integer> consumedVolumeKeys=new java.util.HashSet<>();
    private android.os.PowerManager power;
    private android.os.PowerManager.OnThermalStatusChangedListener thermalListener;
    private final android.content.BroadcastReceiver powerReceiver=new android.content.BroadcastReceiver(){
        @Override public void onReceive(android.content.Context context,Intent intent){updatePowerMode();}
    };
    private String loadingOrigin="", loadingKey="";
    private int loadingAttempt=-1;
    private String confirmedOrigin="", confirmedKey="";
    private final java.util.concurrent.ExecutorService network=java.util.concurrent.Executors.newSingleThreadExecutor();
    private int connectionAttempt=0;
    private final android.os.Handler handler=new android.os.Handler(android.os.Looper.getMainLooper());
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs=getSharedPreferences("connection", MODE_PRIVATE);
        power=getSystemService(android.os.PowerManager.class);
        thermalListener=status->runOnUiThread(this::updatePowerMode);
        power.addThermalStatusListener(thermalListener);
        android.content.IntentFilter powerFilter=new android.content.IntentFilter(android.os.PowerManager.ACTION_POWER_SAVE_MODE_CHANGED);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(powerReceiver,powerFilter,RECEIVER_NOT_EXPORTED);else registerReceiver(powerReceiver,powerFilter);
        web=new WebView(this);
        web.setBackgroundColor(Color.rgb(22,19,21));
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);
        getWindow().getDecorView().setSystemUiVisibility(0);
        getWindow().setDecorFitsSystemWindows(false);
        web.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(i.left,i.top,i.right,i.bottom);return insets;
        });
        setContentView(web);
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false);
        s.setAllowContentAccess(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setJavaScriptCanOpenWindowsAutomatically(false); s.setSupportMultipleWindows(false);
        s.setBuiltInZoomControls(false); s.setDisplayZoomControls(false);
        WebView.setWebContentsDebuggingEnabled(false);
        android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest r){
                String u=r.getUrl().toString();
                if(!r.isForMainFrame()) return !Endpoint.sameOrigin(origin,u);
                if(u.equals("musicflow://settings")){runOnUiThread(()->showPairing(false));return true;}
                if(Endpoint.sameOrigin(origin,u)) return false;
                if(r.hasGesture() && "https".equals(r.getUrl().getScheme()) && "genius.com".equals(r.getUrl().getHost())){
                    try{startActivity(new Intent(Intent.ACTION_VIEW,r.getUrl()));}catch(Exception e){toast("Нет браузера");}
                }
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest r){
                String u=r.getUrl().toString();
                if(Endpoint.sameOrigin(origin,u)||u.startsWith("blob:"))return null;
                if(Endpoint.isPublicCover(u,r.getMethod(),r.isForMainFrame(),r.getRequestHeaders()))return null;
                return new WebResourceResponse("text/plain","UTF-8",403,"Blocked",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageFinished(WebView view,String url){
                if(!Endpoint.sameOrigin(origin,url))return;
                if(errorShown||!connecting||loadingAttempt!=connectionAttempt)return;
                view.evaluateJavascript("(function(){const s=document.getElementById('edit-connection');if(s)s.onclick=function(){location.href='musicflow://settings';};const a=document.getElementById('lyrics-link');if(a)a.removeAttribute('target');if(typeof api==='function'){window.__mfProbe='pending';api('status').then(()=>window.__mfProbe='ok').catch(()=>window.__mfProbe='failed');}else window.__mfProbe='missing';})()",null);
                verifyWebView(loadingAttempt,0);
            }
            @Override public void onReceivedHttpError(WebView v,WebResourceRequest r,WebResourceResponse e){
                if(r.isForMainFrame()&&!errorShown){errorShown=true;runOnUiThread(()->showRecovery("WebView: HTTP "+e.getStatusCode()));}
            }
            @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame()&&!errorShown){errorShown=true;runOnUiThread(()->showRecovery("WebView: ошибка "+e.getErrorCode()+". Проверь Wi-Fi и VPN."));}
            }
        });
        if(Build.VERSION.SDK_INT>=33)getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0,this::back);
        try{origin=Endpoint.normalize(prefs.getString("origin",""));key=prefs.getString("key","");}catch(Exception e){origin="";}
        if(origin.isEmpty()||!Endpoint.validKey(key))showPairing(true);else {confirmedOrigin=origin;confirmedKey=key;connect();}
    }
    private void verifyWebView(int attempt,int round){
        handler.postDelayed(()->{
            if(isFinishing()||isDestroyed()||attempt!=connectionAttempt||web==null||errorShown)return;
            web.evaluateJavascript("window.__mfProbe||'pending'",value->{
                if(isFinishing()||isDestroyed()||attempt!=connectionAttempt||errorShown)return;
                if("\"ok\"".equals(value)){
                    confirmedOrigin=loadingOrigin;confirmedKey=loadingKey;
                    prefs.edit().putString("origin",confirmedOrigin).putString("key",confirmedKey).apply();
                    connecting=false;
                    if(!stopped){startRemoteSession();installNativeBridge();updatePowerMode();}
                    if(stopped)pauseWebTimers();
                    web.setContentDescription(null);
                    if(pairing!=null&&pairing.isShowing())pairing.dismiss();
                    return;
                }
                if(round<8&&"\"pending\"".equals(value)){verifyWebView(attempt,round+1);return;}
                errorShown=true;
                showRecovery("Mac принял код, но веб-пульт не запустился. Проверь версию MusicFlow и Android System WebView.");
            });
        },500);
    }
    private boolean hasLanPermission(){
        return Build.VERSION.SDK_INT<37||checkSelfPermission(LAN)==PackageManager.PERMISSION_GRANTED;
    }
    private void connect(){
        RemotePlaybackService service=RemotePlaybackService.current;
        if(service!=null&&!service.matches(origin,key))stopService(new Intent(this,RemotePlaybackService.class));
        closeNativeBridge();
        if(!hasLanPermission()){
            pairingBusy(true,"Разреши доступ к локальной сети…");
            requestPermissions(new String[]{LAN},REQUEST_LAN);
            return;
        }
        final String target=origin, secret=key;
        final int attempt=++connectionAttempt;
        errorShown=false;connecting=true;
        pairingBusy(true,"Проверяем подключение к Mac…");
        web.setContentDescription("Подключение к Mac");
        network.execute(()->{
            ConnectionProbe.Result result=ConnectionProbe.check(target,secret);
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed()||attempt!=connectionAttempt)return;
                if(!result.ok){showRecovery(!hasLanPermission()?"Нет разрешения на доступ к локальной сети. Проверь «Устройства поблизости».":result.message);return;}
                pairingBusy(true,"Открываем плеер…");
                loadingOrigin=target;loadingKey=secret;loadingAttempt=attempt;
                handler.postDelayed(()->{
                    if(!isFinishing()&&!isDestroyed()&&connecting&&attempt==connectionAttempt){
                        errorShown=true;web.stopLoading();showRecovery("Плеер не загрузился вовремя. Попробуй снова.");
                    }
                },15000);
                web.loadUrl(target+"/?native=1&reload="+System.currentTimeMillis()+"#"+secret);
            });
        });
    }
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] grants){
        super.onRequestPermissionsResult(r,p,grants);
        if(r==REQUEST_LAN){
            if(grants.length>0&&grants[0]==PackageManager.PERMISSION_GRANTED){connect();return;}
            connecting=false;
            pairingBusy(false,"Нет доступа к локальной сети. Разреши «Устройства поблизости» в настройках MusicFlow.");
            if(isFinishing()||isDestroyed())return;
            new AlertDialog.Builder(this).setTitle("Доступ к локальной сети")
                .setMessage("MusicFlow нужен доступ к Mac в домашней сети. Разреши доступ в настройках приложения и повтори подключение.")
                .setPositiveButton("Настройки",(d,w)->startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,android.net.Uri.parse("package:"+getPackageName()))))
                .setNegativeButton("Отмена",null).show();
        }
    }
    private android.graphics.drawable.GradientDrawable glass(int top,int bottom,int stroke,int radius){
        android.graphics.drawable.GradientDrawable d=new android.graphics.drawable.GradientDrawable(
            android.graphics.drawable.GradientDrawable.Orientation.TL_BR,new int[]{top,bottom});
        d.setCornerRadius(dp(radius));if(stroke!=0)d.setStroke(dp(1),stroke);return d;
    }
    private TextView label(String text,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(text);t.setTextSize(size);t.setTextColor(color);
        t.setTypeface(android.graphics.Typeface.create("sans-serif",bold?android.graphics.Typeface.BOLD:android.graphics.Typeface.NORMAL));
        t.setIncludeFontPadding(false);return t;
    }
    private void add(LinearLayout parent,View child,int top){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(top);parent.addView(child,p);
    }
    private EditText field(String hint,int kind){
        EditText e=new EditText(this);e.setSingleLine(true);e.setTextSize(15);
        e.setInputType(kind);e.setTextColor(0xfff8f6f7);e.setHint(hint);e.setHintTextColor(0xffaaa2a8);
        e.setTypeface(android.graphics.Typeface.DEFAULT);e.setPadding(dp(16),dp(14),dp(16),dp(14));
        e.setBackground(glass(0x38ffffff,0x12ffffff,0x24ffffff,15));
        e.setMinHeight(dp(52));e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        e.setSaveEnabled(false);return e;
    }
    private android.widget.Button action(String text,boolean primary){
        android.widget.Button b=new android.widget.Button(this);b.setText(text);b.setAllCaps(false);
        b.setTextSize(15);b.setTextColor(primary?0xffffffff:0xffc5bec2);
        b.setTypeface(android.graphics.Typeface.create("sans-serif-medium",android.graphics.Typeface.NORMAL));
        b.setMinHeight(dp(48));b.setElevation(0);b.setStateListAnimator(null);
        b.setBackground(primary?glass(0xffff826e,0xffff4b38,0x66ffffff,16):glass(0x18ffffff,0x08ffffff,0,16));
        return b;
    }
    private void pairingBusy(boolean busy,String message){
        if(pairing==null||!pairing.isShowing())return;
        pairingButton.setEnabled(!busy);pairingButton.setAlpha(busy?.65f:1f);
        pairingAddress.setEnabled(!busy);
        pairingStatus.setText(message);pairingStatus.setTextColor(busy?0xffc9c0c5:0xffff9b88);
    }
    private void showPairing(boolean required){
        if(isFinishing()||isDestroyed()||(pairing!=null&&pairing.isShowing()))return;
        connectionAttempt++;connecting=false;
        consumedVolumeKeys.clear();
        setRemoteControls(false);
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(24),dp(28),dp(24),dp(20));
        content.setBackground(glass(0xff34282d,0xff19171e,0x30ffffff,28));
        TextView brand=label("MusicFlow",13,0xffff8874,true);add(content,brand,0);
        add(content,label("Подключение",26,0xfff7f4f5,true),12);
        TextView caption=label("Скопируй ссылку на пульт из MusicFlow на Mac и вставь сюда. Подключение сохранится автоматически.",15,0xffc1b8bf,false);
        caption.setLineSpacing(dp(3),1f);add(content,caption,10);
        add(content,label("Ссылка на пульт",13,0xffc1b8bf,false),20);
        pairingAddress=field("http://…",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        pairingAddress.setContentDescription("Ссылка на пульт");
        add(content,pairingAddress,8);
        pairingStatus=label("",13,0xffff9b88,false);pairingStatus.setMinHeight(dp(22));add(content,pairingStatus,12);
        pairingButton=action("Подключить",true);add(content,pairingButton,8);
        android.widget.Button cancel=action(required?"Закрыть":"Отмена",false);add(content,cancel,8);
        android.widget.ScrollView scroll=new android.widget.ScrollView(this);scroll.setFillViewport(false);scroll.addView(content);
        pairing=new AlertDialog.Builder(this).setView(scroll).create();
        pairing.setOnDismissListener(d->setRemoteControls(true));
        pairing.setOnCancelListener(d->cancelPairing(required));
        cancel.setOnClickListener(v->{pairing.dismiss();cancelPairing(required);});
        pairingButton.setOnClickListener(v->{
            if(connecting)return;
            try{
                Endpoint.Pairing input=Endpoint.parseLink(pairingAddress.getText().toString());
                origin=input.origin;key=input.key;
                ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(pairingAddress.getWindowToken(),0);
                connect();
            }catch(IllegalArgumentException e){pairingBusy(false,e.getMessage());}
            catch(Exception e){pairingBusy(false,"Проверь ссылку на пульт");}
        });
        pairing.show();
        android.view.Window w=pairing.getWindow();
        if(w!=null){w.setBackgroundDrawableResource(android.R.color.transparent);w.setLayout(Math.min(dp(420),getResources().getDisplayMetrics().widthPixels-dp(32)),-2);w.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN|android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);}
        content.setFocusableInTouchMode(true);content.requestFocus();
    }
    private void cancelPairing(boolean required){
        boolean changed=!origin.equals(confirmedOrigin)||!key.equals(confirmedKey)||connecting;
        connectionAttempt++;connecting=false;
        if(required){web.stopLoading();finish();return;}
        if(!confirmedOrigin.isEmpty()&&Endpoint.validKey(confirmedKey)){
            origin=confirmedOrigin;key=confirmedKey;
            if(changed){web.stopLoading();connect();}
        }else finish();
    }
    private void showRecovery(){
        showRecovery("Проверь Wi-Fi, VPN и запущенный MusicFlow на Mac.");
    }
    private void showRecovery(String message){
        connecting=false;
        if(stopped)pauseWebTimers();
        if(web!=null)web.setContentDescription(null);
        if(pairing!=null&&pairing.isShowing()){pairingBusy(false,message);return;}
        if(isFinishing()||isDestroyed()||(recovery!=null&&recovery.isShowing()))return;
        setRemoteControls(false);
        recovery=new AlertDialog.Builder(this).setTitle("Не удалось подключиться").setMessage(message)
            .setPositiveButton("Повторить",(d,w)->connect()).setNeutralButton("Подключение",(d,w)->showPairing(false)).setNegativeButton("Закрыть",null).show();
        recovery.setOnDismissListener(d->setRemoteControls(pairing==null||!pairing.isShowing()));
    }
    // Android 12 legacy callback only; API 33+ uses the registered OnBackInvokedCallback.
    @android.annotation.SuppressLint("GestureBackNavigation")
    @Override public void onBackPressed(){if(Build.VERSION.SDK_INT<33)back();}
    private void back(){
        if(isFinishing()||isDestroyed()||web==null)return;
        if(connecting){connectionAttempt++;connecting=false;web.stopLoading();showPairing(false);return;}
        web.evaluateJavascript("(function(){const l=document.getElementById('lyrics-panel'),q=document.getElementById('library-screen'),c=document.getElementById('connection');if(l&&!l.hidden){document.getElementById('lyrics-close').click();return true}if(c&&c.open){c.open=false;return true}if(q&&!q.hidden){document.getElementById('tab-player').click();return true}return false})()",result->{if(!isFinishing()&&!isDestroyed()&&!"true".equals(result))new AlertDialog.Builder(this).setItems(new String[]{"Подключение","Закрыть приложение"},(d,w)->{if(w==0)showPairing(false);else finish();}).show();});
    }
    private void pauseWebTimers(){if(web!=null&&!timersPaused){web.pauseTimers();timersPaused=true;}}
    private void resumeWebTimers(){if(web!=null&&timersPaused){web.resumeTimers();timersPaused=false;}}
    @Override protected void onStart(){super.onStart();stopped=false;resumeWebTimers();if(!connecting&&!errorShown&&!confirmedOrigin.isEmpty()){startRemoteSession();installNativeBridge();}if(web!=null)web.evaluateJavascript("if(typeof tick==='function')tick(true)",null);}
    @Override protected void onStop(){stopped=true;consumedVolumeKeys.clear();RemotePlaybackService service=RemotePlaybackService.current;if(service!=null)service.visible(false);if(!connecting)pauseWebTimers();super.onStop();}
    @Override protected void onPause(){super.onPause();if(web!=null)web.onPause();}
    @Override protected void onResume(){super.onResume();if(web!=null)web.onResume();updatePowerMode();}
    @Override protected void onDestroy(){connectionAttempt++;closeNativeBridge();handler.removeCallbacksAndMessages(null);network.shutdownNow();if(power!=null&&thermalListener!=null)power.removeThermalStatusListener(thermalListener);unregisterReceiver(powerReceiver);if(pairing!=null)pairing.dismiss();if(recovery!=null)recovery.dismiss();if(web!=null){resumeWebTimers();web.stopLoading();web.destroy();web=null;}super.onDestroy();}
    private void updatePowerMode(){
        if(web==null||power==null||stopped)return;
        boolean conserve=power.isPowerSaveMode()||power.getCurrentThermalStatus()>=android.os.PowerManager.THERMAL_STATUS_MODERATE;
        web.evaluateJavascript("document.documentElement.classList.toggle('native-conserve',"+conserve+")",null);
    }
    private void setRemoteControls(boolean enabled){RemotePlaybackService service=RemotePlaybackService.current;if(service!=null)service.controlsEnabled(enabled);}
    private void startRemoteSession(){
        if(stopped||connecting||errorShown||!hasLanPermission()||confirmedOrigin.isEmpty()||!Endpoint.validKey(confirmedKey))return;
        try{
            RemotePlaybackService service=RemotePlaybackService.current;
            if(service!=null&&service.matches(confirmedOrigin,confirmedKey)){service.visible(true);return;}
            startForegroundService(new Intent(this,RemotePlaybackService.class).setAction("connect").putExtra("origin",confirmedOrigin).putExtra("key",confirmedKey));
        }catch(RuntimeException e){toast("Системный плеер недоступен. Пульт продолжает работать.");}
    }
    private void closeNativeBridge(){if(nativePort!=null){nativePort.close();nativePort=null;}}
    private void installNativeBridge(){
        if(web==null||stopped||connecting||nativePort!=null||!Endpoint.sameOrigin(confirmedOrigin,web.getUrl()))return;
        final String expectedOrigin=confirmedOrigin,expectedKey=confirmedKey;
        final int attempt=connectionAttempt;
        // A transferred port is scoped to the paired origin; no all-frame JavascriptInterface.
        web.evaluateJavascript("(function(){if(window.__mfNativePort)window.__mfNativePort.close();window.addEventListener('message',function receive(e){if(e.data!=='musicflow-native-v1'||!e.ports[0])return;window.removeEventListener('message',receive);const p=e.ports[0];window.__mfNativePort=p;if(!window.__mfOriginalApi&&typeof api==='function'){window.__mfOriginalApi=api;window.api=async function(path,body){const d=await window.__mfOriginalApi(path,body);if(/^status(?:\\?|$)/.test(path)&&window.__mfNativePort){try{window.__mfNativePort.postMessage(JSON.stringify(d));}catch(_){}}return d;};}if(typeof tick==='function')tick(true);});})()",ignored->{
            if(web==null||stopped||attempt!=connectionAttempt||!Endpoint.sameOrigin(expectedOrigin,web.getUrl()))return;
            android.webkit.WebMessagePort[] ports=web.createWebMessageChannel();nativePort=ports[0];
            nativePort.setWebMessageCallback(new android.webkit.WebMessagePort.WebMessageCallback(){
                @Override public void onMessage(android.webkit.WebMessagePort port,android.webkit.WebMessage message){
                    if(stopped||connecting||attempt!=connectionAttempt||web==null||!Endpoint.sameOrigin(expectedOrigin,web.getUrl()))return;
                    String data=message.getData();if(data==null||data.length()>262144)return;
                    RemotePlaybackService service=RemotePlaybackService.current;
                    if(service!=null)try{service.snapshot(expectedOrigin,expectedKey,new org.json.JSONObject(data));}catch(org.json.JSONException ignored){}
                }
            });
            web.postWebMessage(new android.webkit.WebMessage("musicflow-native-v1",new android.webkit.WebMessagePort[]{ports[1]}),android.net.Uri.parse(expectedOrigin));
        });
    }
    @Override public boolean dispatchKeyEvent(android.view.KeyEvent event){
        int code=event.getKeyCode();
        if(code!=android.view.KeyEvent.KEYCODE_VOLUME_UP&&code!=android.view.KeyEvent.KEYCODE_VOLUME_DOWN)return super.dispatchKeyEvent(event);
        if(event.getAction()==android.view.KeyEvent.ACTION_UP&&consumedVolumeKeys.remove(code))return true;
        RemotePlaybackService service=RemotePlaybackService.current;
        if(event.getAction()==android.view.KeyEvent.ACTION_DOWN&&!stopped&&!connecting&&!errorShown
            &&(pairing==null||!pairing.isShowing())&&(recovery==null||!recovery.isShowing())
            &&!(getCurrentFocus() instanceof EditText)&&service!=null&&service.matches(confirmedOrigin,confirmedKey)
            &&service.adjustVolume(code==android.view.KeyEvent.KEYCODE_VOLUME_UP?android.media.AudioManager.ADJUST_RAISE:android.media.AudioManager.ADJUST_LOWER)){
            consumedVolumeKeys.add(code);return true;
        }
        return super.dispatchKeyEvent(event);
    }
    private void toast(String text){Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}
}

