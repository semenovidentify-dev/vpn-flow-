package media.musicflow.remote;
import android.app.Activity;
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
    private android.widget.FrameLayout root;
    private android.widget.ScrollView pairingPanel;
    private int insetTop,insetBottom,insetLeft,insetRight,imeBottom;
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
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);
        getWindow().setStatusBarContrastEnforced(false);
        getWindow().setNavigationBarContrastEnforced(false);
        getWindow().getDecorView().setSystemUiVisibility(0);
        getWindow().setDecorFitsSystemWindows(false);
        root=new android.widget.FrameLayout(this);
        root.setBackgroundColor(Color.rgb(22,19,21));
        root.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            int ime=insets.getInsets(WindowInsets.Type.ime()).bottom;
            boolean changed=insetLeft!=i.left||insetTop!=i.top||insetRight!=i.right||insetBottom!=i.bottom||imeBottom!=ime;
            insetLeft=i.left;insetTop=i.top;insetRight=i.right;insetBottom=i.bottom;imeBottom=ime;
            applyPairingInsets();
            if(changed)applyWebLayout(web);
            return insets;
        });
        setContentView(root);
        getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        if(Build.VERSION.SDK_INT>=33)getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0,this::back);
        try{origin=Endpoint.normalize(prefs.getString("origin",""));key=prefs.getString("key","");}catch(Exception e){origin="";}
        if(origin.isEmpty()||!Endpoint.validKey(key))showPairing(true);else {confirmedOrigin=origin;confirmedKey=key;connect();}
    }
    // Do not initialize Chromium on the first, unpaired launch. The native screen can draw immediately.
    private void initWeb(){
        if(web!=null)return;
        web=new WebView(this);
        web.setBackgroundColor(Color.rgb(22,19,21));
        if(pairingPanel!=null)web.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        root.addView(web,0,new android.widget.FrameLayout.LayoutParams(-1,-1));
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false);
        s.setAllowContentAccess(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setJavaScriptCanOpenWindowsAutomatically(false); s.setSupportMultipleWindows(false);
        s.setBuiltInZoomControls(false); s.setDisplayZoomControls(false);
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0);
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
                applyWebLayout(view);
                view.evaluateJavascript(NativePlayerScript.CONTROL_LAYOUT,null);
                view.evaluateJavascript(NativePlayerScript.VISUAL_GUARD,null);
                view.evaluateJavascript(NativePlayerScript.ARTWORK_PIPELINE,null);
                if(errorShown||!connecting||loadingAttempt!=connectionAttempt)return;
                view.evaluateJavascript("(function(){const s=document.getElementById('edit-connection');if(s)s.onclick=function(){location.href='musicflow://settings';};const a=document.getElementById('lyrics-link');if(a)a.removeAttribute('target');if(typeof api==='function'){window.__mfProbe='pending';api('status').then(()=>window.__mfProbe='ok').catch(()=>window.__mfProbe='failed');}else window.__mfProbe='missing';})()",null);
                verifyWebView(loadingAttempt,0);
            }
            @Override public void onReceivedHttpError(WebView v,WebResourceRequest r,WebResourceResponse e){
                if(r.isForMainFrame()&&!errorShown&&Endpoint.sameOrigin(origin,r.getUrl().toString())){errorShown=true;runOnUiThread(()->showRecovery("Mac ответил HTTP "+e.getStatusCode()+". Попробуй снова."));}
            }
            @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame()&&!errorShown&&Endpoint.sameOrigin(origin,r.getUrl().toString())){errorShown=true;runOnUiThread(()->showRecovery("Не удалось открыть плеер. Проверь Wi-Fi и VPN."));}
            }
        });
    }
    private int logicalPx(int value){return Math.round(value/getResources().getDisplayMetrics().density);}
    private void applyPairingInsets(){
        if(pairingPanel!=null)pairingPanel.setPadding(insetLeft,insetTop,insetRight,Math.max(insetBottom,imeBottom));
    }
    // Full-bleed WebView for the ambient artwork. Only controls receive safe-area padding.
    private void applyWebLayout(WebView view){
        if(view==null||!Endpoint.sameOrigin(origin,view.getUrl()))return;
        int top=logicalPx(insetTop),bottom=logicalPx(insetBottom);
        int gutter=Math.max(22,logicalPx(Math.max(insetLeft,insetRight))+8);
        int contentBottom=Math.max(20,logicalPx(Math.max(insetBottom,imeBottom))+12);
        view.evaluateJavascript("(function(){const h=document.documentElement;h.style.setProperty('--shell-top','"+Math.max(16,top+16)+"px');h.style.setProperty('--bottom-space','"+contentBottom+"px');h.style.setProperty('--shell-gutter','"+gutter+"px');h.style.setProperty('--shell-width','min(460px,max(200px,calc(100dvh - "+(342+top+bottom)+"px)))');const v=document.getElementById('volume');if(v){v.oninput=null;v.onchange=null;v.tabIndex=-1;const box=v.closest('.volume');if(box){box.style.setProperty('display','none','important');box.setAttribute('aria-hidden','true');}}const b=document.querySelector('#player-screen .buttons');if(b){b.style.setProperty('margin','auto 0','important');b.style.setProperty('padding-bottom','0','important');}const t=document.querySelector('#player-screen .track'),l=document.querySelector('#player-screen .timeline');if(t)t.style.setProperty('padding-top','clamp(10px,calc(28px + (100dvh - 800px)*.12),36px)','important');if(l)l.style.setProperty('margin-top','clamp(6px,calc(18px + (100dvh - 800px)*.08),26px)','important');})()",null);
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
                    closePairingPanel();setRemoteControls(true);
                    if(!stopped){startRemoteSession();installNativeBridge();updatePowerMode();}
                    if(stopped)pauseWebTimers();
                    web.setContentDescription(null);
                    return;
                }
                if(round<18&&"\"pending\"".equals(value)){verifyWebView(attempt,round+1);return;}
                errorShown=true;
                showRecovery("Mac принял код, но веб-пульт не запустился. Проверь версию MusicFlow и Android System WebView.");
            });
        },round==0?0:250);
    }
    private boolean hasLanPermission(){
        return Build.VERSION.SDK_INT<37||checkSelfPermission(LAN)==PackageManager.PERMISSION_GRANTED;
    }
    private void connect(){
        if(isFinishing()||isDestroyed())return;
        // A saved connection restores the player without exposing the setup form.
        if(pairingPanel==null&&(confirmedOrigin.isEmpty()||!Endpoint.validKey(confirmedKey)||!origin.equals(confirmedOrigin)||!key.equals(confirmedKey)))openPairingPanel();
        setRemoteControls(false);
        if(!stopped)resumeWebTimers();
        connecting=true;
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
        if(web!=null)web.setContentDescription("Подключение к Mac");
        network.execute(()->{
            ConnectionProbe.Result result=ConnectionProbe.check(target,secret);
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed()||attempt!=connectionAttempt)return;
                if(!result.ok){showRecovery(!hasLanPermission()?"Нет разрешения на доступ к локальной сети. Проверь «Устройства поблизости».":result.message);return;}
                pairingBusy(true,"Открываем плеер…");
                try{initWeb();}catch(RuntimeException e){showRecovery("Не удалось запустить Android System WebView.");return;}
                web.setContentDescription("Подключение к Mac");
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
            showRecovery("Доступ к локальной сети не предоставлен. Разреши его в настройках MusicFlow.");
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
        EditText e=new EditText(this);e.setTextSize(15);
        e.setInputType(kind);e.setSingleLine(true);e.setTextColor(0xfff8f6f7);e.setHint(hint);e.setHintTextColor(0xffaaa2a8);
        e.setTypeface(android.graphics.Typeface.DEFAULT);e.setGravity(android.view.Gravity.CENTER_VERTICAL|android.view.Gravity.START);
        e.setIncludeFontPadding(false);e.setPadding(dp(16),0,dp(16),0);
        android.graphics.drawable.GradientDrawable caret=new android.graphics.drawable.GradientDrawable();
        caret.setColor(0xffff563f);caret.setSize(dp(2),dp(22));e.setTextCursorDrawable(caret);e.setHighlightColor(0x55ff563f);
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
        if(pairingPanel==null)return;
        pairingButton.setEnabled(!busy);pairingButton.setAlpha(busy?.65f:1f);
        pairingAddress.setEnabled(!busy);
        pairingStatus.setText(message);pairingStatus.setTextColor(busy?0xffc9c0c5:0xffff9b88);
        pairingStatus.setVisibility(message.isEmpty()?View.GONE:View.VISIBLE);
    }
    private void showPairing(boolean required){
        if(isFinishing()||isDestroyed()||pairingPanel!=null)return;
        connectionAttempt++;connecting=false;consumedVolumeKeys.clear();setRemoteControls(false);closeNativeBridge();
        openPairingPanel();pauseWebTimers();
        pairingBusy(false,"");
    }
    private void openPairingPanel(){
        if(pairingPanel!=null)return;
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(24),dp(40),dp(24),dp(24));
        content.setBackground(glass(0xff34282d,0xff19171e,0,0));
        TextView brand=label("MusicFlow",13,0xffff8874,true);add(content,brand,0);
        add(content,label("Подключение",26,0xfff7f4f5,true),12);
         pairingAddress=field("http://…",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        pairingAddress.setContentDescription("Ссылка на пульт");add(content,pairingAddress,24);
        pairingStatus=label("",13,0xffff9b88,false);pairingStatus.setMinHeight(dp(22));add(content,pairingStatus,12);pairingStatus.setVisibility(View.GONE);
        pairingButton=action("Подключить",true);add(content,pairingButton,8);
        pairingPanel=new android.widget.ScrollView(this);pairingPanel.setFillViewport(true);pairingPanel.setBackgroundColor(0xff19171e);pairingPanel.setClickable(true);pairingPanel.addView(content);
        root.addView(pairingPanel,new android.widget.FrameLayout.LayoutParams(-1,-1));
        applyPairingInsets();root.requestApplyInsets();
        if(web!=null)web.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        pairingButton.setOnClickListener(v->{
            if(connecting)return;
            try{
                String input=pairingAddress.getText().toString().trim();
                if(!input.isEmpty()||origin.isEmpty()||!Endpoint.validKey(key)){
                    Endpoint.Pairing parsed=Endpoint.parseLink(input);
                    origin=parsed.origin;key=parsed.key;
                }
                ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(pairingAddress.getWindowToken(),0);
                connect();
            }catch(IllegalArgumentException e){pairingBusy(false,e.getMessage());}
            catch(Exception e){pairingBusy(false,"Проверь ссылку на пульт");}
        });
        content.setFocusableInTouchMode(true);content.requestFocus();
    }
    private void closePairingPanel(){
        if(pairingPanel==null)return;
        root.removeView(pairingPanel);pairingPanel=null;pairingAddress=null;pairingStatus=null;pairingButton=null;
        if(web!=null)web.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        setRemoteControls(true);
    }
    private void showRecovery(String message){
        if(isFinishing()||isDestroyed())return;
        connectionAttempt++;connecting=false;errorShown=true;closeNativeBridge();
        if(web!=null){web.stopLoading();web.setContentDescription(null);}
        pauseWebTimers();setRemoteControls(false);
        stopService(new Intent(this,RemotePlaybackService.class));
        openPairingPanel();pairingBusy(false,message);pairingButton.setText("Подключить");
    }
    // Android 12 legacy callback only; API 33+ uses the registered OnBackInvokedCallback.
    @android.annotation.SuppressLint("GestureBackNavigation")
    @Override public void onBackPressed(){if(Build.VERSION.SDK_INT<33)back();}
    private void back(){
        if(isFinishing()||isDestroyed())return;
        if(pairingPanel!=null){
            if(connecting)return;
            if(web!=null&&!errorShown&&!confirmedOrigin.isEmpty()&&Endpoint.sameOrigin(confirmedOrigin,web.getUrl())){
                closePairingPanel();resumeWebTimers();startRemoteSession();installNativeBridge();
                web.evaluateJavascript("if(typeof tick==='function')tick(true)",null);
            }else finish();
            return;
        }
        if(web==null){finish();return;}
        web.evaluateJavascript("(function(){const l=document.getElementById('lyrics-panel'),q=document.getElementById('library-screen'),c=document.getElementById('connection');if(l&&!l.hidden){document.getElementById('lyrics-close').click();return true}if(c&&c.open){c.open=false;return true}if(q&&!q.hidden){document.getElementById('tab-player').click();return true}return false})()",result->{if(!isFinishing()&&!isDestroyed()&&!"true".equals(result))finish();});
    }
    private void pauseWebTimers(){if(web!=null&&!timersPaused){web.pauseTimers();timersPaused=true;}}
    private void resumeWebTimers(){if(web!=null&&timersPaused){web.resumeTimers();timersPaused=false;}}
    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);
        setIntent(intent);
        // Notification/launcher re-entry must not restart pairing or reload the WebView.
    }
    @Override protected void onStart(){super.onStart();stopped=false;if(pairingPanel==null||connecting)resumeWebTimers();if(pairingPanel==null&&!connecting&&!errorShown&&!confirmedOrigin.isEmpty()){startRemoteSession();installNativeBridge();}if(web!=null&&pairingPanel==null)web.evaluateJavascript("window.__mfResumeAt=Date.now();if(typeof tick==='function'&&typeof refreshing!=='undefined'&&!refreshing&&typeof timeline!=='undefined'&&Date.now()-timeline.at>1000)tick(true)",null);}
    @Override protected void onStop(){stopped=true;consumedVolumeKeys.clear();RemotePlaybackService service=RemotePlaybackService.current;if(isFinishing()&&!isChangingConfigurations()){stopService(new Intent(this,RemotePlaybackService.class));}else if(service!=null)service.visible(false);if(!connecting)pauseWebTimers();super.onStop();}
    @Override protected void onPause(){super.onPause();if(web!=null)web.onPause();}
    @Override protected void onResume(){super.onResume();if(web!=null)web.onResume();updatePowerMode();}
    @Override protected void onDestroy(){connectionAttempt++;closeNativeBridge();handler.removeCallbacksAndMessages(null);network.shutdownNow();if(power!=null&&thermalListener!=null)power.removeThermalStatusListener(thermalListener);unregisterReceiver(powerReceiver);if(web!=null){resumeWebTimers();web.stopLoading();web.destroy();web=null;}super.onDestroy();}
    private void updatePowerMode(){
        if(web==null||power==null||stopped)return;
        boolean conserve=power.isPowerSaveMode()||power.getCurrentThermalStatus()>=android.os.PowerManager.THERMAL_STATUS_MODERATE;
        web.evaluateJavascript("document.documentElement.classList.toggle('native-conserve',"+conserve+")",null);
    }
    private void setRemoteControls(boolean enabled){RemotePlaybackService service=RemotePlaybackService.current;if(service!=null)service.controlsEnabled(enabled);}
    private void startRemoteSession(){
        if(stopped||connecting||errorShown||pairingPanel!=null||!hasLanPermission()||confirmedOrigin.isEmpty()||!Endpoint.validKey(confirmedKey))return;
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
            &&pairingPanel==null
            &&!(getCurrentFocus() instanceof EditText)&&service!=null&&service.matches(confirmedOrigin,confirmedKey)
            &&service.adjustVolumeWithUi(code==android.view.KeyEvent.KEYCODE_VOLUME_UP?android.media.AudioManager.ADJUST_RAISE:android.media.AudioManager.ADJUST_LOWER)){
            consumedVolumeKeys.add(code);return true;
        }
        return super.dispatchKeyEvent(event);
    }
    private void toast(String text){Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}
}

