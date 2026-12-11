package media.semenov.salesflow;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import java.io.File;
import java.io.ByteArrayInputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.security.SecureRandom;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import org.json.JSONObject;
public class MainActivity extends Activity {
    private WebView web;
    private static final String BASE="http://127.0.0.1:47822";
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setPadding(32,64,32,32);
        Button local=new Button(this);local.setText("Локальный режим");local.setOnClickListener(v->startLocal());l.addView(local);
        Button remote=new Button(this);remote.setText("Mac — удалённый режим (Lab)");remote.setOnClickListener(v->startActivity(new Intent(this,RemoteActivity.class)));l.addView(remote);
        setContentView(l);
    }
    private void startLocal(){
        showStatus("Запуск Sales Flow…");
        startForegroundService(new Intent(this,CoreService.class));
        new Thread(() -> {
            for(int i=0;i<120&&!isFinishing()&&!isDestroyed();i++) {
                try {
                    File f=new File(getFilesDir(),"salesflow/secrets.json");
                    String token=new JSONObject(new String(Files.readAllBytes(f.toPath()),java.nio.charset.StandardCharsets.UTF_8)).getString("web_token");
                    if(!token.matches("[A-Za-z0-9_-]{32,100}")) throw new Exception();
                    if(!verifyCore(token)) throw new Exception();
                    runOnUiThread(() -> {if(!isFinishing() && !isDestroyed()) open(token);}); return;
                }catch(Exception e){try{Thread.sleep(500);}catch(InterruptedException x){return;}}
            }
            runOnUiThread(() -> {if(!isFinishing()&&!isDestroyed()) showRetry("Служба не запустилась. Повторите запуск.");});
        }).start();
    }
    private boolean verifyCore(String token) throws Exception {
        byte[] nonce = new byte[24];
        new SecureRandom().nextBytes(nonce);
        String challenge=android.util.Base64.encodeToString(nonce,android.util.Base64.URL_SAFE|android.util.Base64.NO_WRAP|android.util.Base64.NO_PADDING);
        HttpURLConnection conn=(HttpURLConnection)new URL(BASE+"/api/android/proof?nonce="+challenge).openConnection(Proxy.NO_PROXY);
        try {
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(500);
            conn.setReadTimeout(1000);
            if(conn.getResponseCode()!=200)return false;
            byte[] result=new byte[64]; int offset=0;
            try(java.io.InputStream in=conn.getInputStream()){
                while(offset<result.length){int n=in.read(result,offset,result.length-offset);if(n<0)return false;offset+=n;}
                if(in.read()!=-1)return false;
            }
            Mac mac=Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(token.getBytes(StandardCharsets.UTF_8),"HmacSHA256"));
            byte[] expected=mac.doFinal(challenge.getBytes(StandardCharsets.US_ASCII));
            StringBuilder hex=new StringBuilder();
            for(byte b:expected)hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
            return MessageDigest.isEqual(result,hex.toString().getBytes(StandardCharsets.US_ASCII));
        } finally {conn.disconnect();}
    }
    private void showRetry(String msg){
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setPadding(32,64,32,32);
        TextView t=new TextView(this);t.setText(msg);l.addView(t);
        Button retry=new Button(this);retry.setText("Повторить");retry.setOnClickListener(v->recreate());l.addView(retry);setContentView(l);
    }
    private void showStatus(String s){TextView t=new TextView(this);t.setPadding(32,64,32,32);t.setText(s);setContentView(t);}
    private void open(String token) {
        WebView.setWebContentsDebuggingEnabled(false);
        web=new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowFileAccessFromFileURLs(false);
        web.getSettings().setAllowUniversalAccessFromFileURLs(false);
        web.getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient(){
            @Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame()&&!isFinishing()&&!isDestroyed())showRetry("Нет связи с локальной службой Sales Flow.");
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView w, WebResourceRequest r) {
                Uri u=r.getUrl();
                if("http".equals(u.getScheme())&&"127.0.0.1".equals(u.getHost())&&u.getPort()==47822)return null;
                return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                Uri u=r.getUrl();
                if("http".equals(u.getScheme())&&"127.0.0.1".equals(u.getHost())&&u.getPort()==47822)return false;
                if(r.isForMainFrame()&&"https".equals(u.getScheme())&&"my.telegram.org".equals(u.getHost()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(Exception ignored){}
                return true;
            }
        });
        setContentView(web);
        android.webkit.CookieManager cm=android.webkit.CookieManager.getInstance();
        cm.setAcceptCookie(true);
        cm.setCookie(BASE+"/","sf_token="+token+"; Path=/; HttpOnly; SameSite=Strict", ok -> {
            if(isFinishing()||isDestroyed())return;
            if(Boolean.TRUE.equals(ok))web.loadUrl(BASE+"/");
            else showRetry("Не удалось создать защищённую сессию интерфейса.");
        });
    }
    @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}
