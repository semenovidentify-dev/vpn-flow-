package media.musicflow.remote;
import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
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
    private final java.util.concurrent.ExecutorService network=java.util.concurrent.Executors.newSingleThreadExecutor();
    private int connectionAttempt=0;
    private final android.os.Handler handler=new android.os.Handler(android.os.Looper.getMainLooper());
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs=getSharedPreferences("connection", MODE_PRIVATE);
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
                return new WebResourceResponse("text/plain","UTF-8",403,"Blocked",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageFinished(WebView view,String url){
                if(!Endpoint.sameOrigin(origin,url))return;
                errorShown=false;
                view.evaluateJavascript("(function(){const s=document.getElementById('edit-connection');if(s)s.onclick=function(){location.href='musicflow://settings';};const a=document.getElementById('lyrics-link');if(a)a.removeAttribute('target');if(typeof api==='function'){window.__mfProbe='pending';api('status').then(()=>window.__mfProbe='ok').catch(()=>window.__mfProbe='failed');}else window.__mfProbe='missing';})()",null);
                verifyWebView(connectionAttempt,0);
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
        if(origin.isEmpty()||!Endpoint.validKey(key))showPairing(true);else connect();
    }
    private void verifyWebView(int attempt,int round){
        handler.postDelayed(()->{
            if(isFinishing()||isDestroyed()||attempt!=connectionAttempt||web==null||errorShown)return;
            web.evaluateJavascript("window.__mfProbe||'pending'",value->{
                if(isFinishing()||isDestroyed()||attempt!=connectionAttempt||errorShown)return;
                if("\"ok\"".equals(value))return;
                if(round<8&&"\"pending\"".equals(value)){verifyWebView(attempt,round+1);return;}
                errorShown=true;
                showRecovery("Mac принял код, но веб-пульт не запустился. Проверь версию MusicFlow и Android System WebView.");
            });
        },500);
    }
    private void connect(){
        if(Build.VERSION.SDK_INT>=37 && getApplicationInfo().targetSdkVersion>=37 && checkSelfPermission(LAN)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{LAN},REQUEST_LAN);return;
        }
        final String target=origin, secret=key;
        final int attempt=++connectionAttempt;
        errorShown=false;
        network.execute(()->{
            ConnectionProbe.Result result=ConnectionProbe.check(target,secret);
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed()||attempt!=connectionAttempt)return;
                if(!result.ok){showRecovery(result.message);return;}
                prefs.edit().putString("origin",target).putString("key",secret).apply();
                web.loadUrl(target+"/?native=1&reload="+System.currentTimeMillis()+"#"+secret);
            });
        });
    }
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] grants){
        super.onRequestPermissionsResult(r,p,grants);
        if(r==REQUEST_LAN){if(grants.length>0&&grants[0]==PackageManager.PERMISSION_GRANTED)connect();else showRecovery();}
    }
    private void showPairing(boolean required){
        if(isFinishing() || isDestroyed() || (pairing!=null&&pairing.isShowing()))return;
        connectionAttempt++;
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(24),dp(8),dp(24),dp(8));
        TextView caption=new TextView(this);caption.setText("Вставь ссылку из MusicFlow на Mac или адрес и код отдельно. Данные сохраняются на телефоне.");content.addView(caption);
        EditText addr=new EditText(this);addr.setSingleLine(true);addr.setHint("IP или ссылка MusicFlow");addr.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);addr.setText(origin);content.addView(addr);
        EditText code=new EditText(this);code.setSingleLine(true);code.setHint("Код подключения");code.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);content.addView(code);
        if(!required&&Endpoint.validKey(key))code.setHint("Оставь пустым, чтобы сохранить код");
        code.setTypeface(android.graphics.Typeface.DEFAULT);
        pairing=new AlertDialog.Builder(this).setTitle("Подключение").setView(content).setPositiveButton("Подключить",null).setNegativeButton(required?"Закрыть":"Отмена",(d,w)->{if(required)finish();}).create();
        pairing.setOnCancelListener(d->{if(required)finish();});
        pairing.setOnShowListener(d->pairing.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            try{
                Endpoint.Pairing input=Endpoint.parse(addr.getText().toString(),code.getText().toString(),origin,key);
                origin=input.origin;key=input.key;
                pairing.dismiss();connect();
            }catch(IllegalArgumentException e){addr.setError(e.getMessage());}catch(Exception e){addr.setError("Проверь локальный IP и порт");}
        }));
        pairing.show();
    }
    private void showRecovery(){
        showRecovery("Проверь Wi-Fi, VPN и запущенный MusicFlow на Mac.");
    }
    private void showRecovery(String message){
        if(isFinishing()||isDestroyed()||(recovery!=null&&recovery.isShowing()))return;
        recovery=new AlertDialog.Builder(this).setTitle("Не удалось подключиться").setMessage(message)
            .setPositiveButton("Повторить",(d,w)->connect()).setNeutralButton("Подключение",(d,w)->showPairing(false)).setNegativeButton("Закрыть",null).show();
    }
    // Android 12 legacy callback only; API 33+ uses the registered OnBackInvokedCallback.
    @android.annotation.SuppressLint("GestureBackNavigation")
    @Override public void onBackPressed(){if(Build.VERSION.SDK_INT<33)back();}
    private void back(){
        if(isFinishing()||isDestroyed()||web==null)return;
        web.evaluateJavascript("(function(){const l=document.getElementById('lyrics-panel'),q=document.getElementById('library-screen'),c=document.getElementById('connection');if(l&&!l.hidden){document.getElementById('lyrics-close').click();return true}if(c&&c.open){c.open=false;return true}if(q&&!q.hidden){document.getElementById('tab-player').click();return true}return false})()",result->{if(!isFinishing()&&!isDestroyed()&&!"true".equals(result))new AlertDialog.Builder(this).setItems(new String[]{"Подключение","Закрыть приложение"},(d,w)->{if(w==0)showPairing(false);else finish();}).show();});
    }
    @Override protected void onPause(){super.onPause();web.onPause();}
    @Override protected void onResume(){super.onResume();if(web!=null)web.onResume();}
    @Override protected void onDestroy(){connectionAttempt++;handler.removeCallbacksAndMessages(null);network.shutdownNow();if(pairing!=null)pairing.dismiss();if(recovery!=null)recovery.dismiss();if(web!=null){web.stopLoading();web.destroy();web=null;}super.onDestroy();}
    private void toast(String text){Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}
}
