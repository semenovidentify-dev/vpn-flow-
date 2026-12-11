package media.semenov.salesflow;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import java.io.File;
import java.net.*;
import java.nio.file.Files;
import org.json.JSONObject;
public class MainActivity extends Activity {
    private WebView web;
    private static final String BASE="http://127.0.0.1:47822";
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        showStatus("Запуск Sales Flow…");
        startForegroundService(new Intent(this,CoreService.class));
        new Thread(() -> {
            for(int i=0;i<120&&!isFinishing();i++) {
                try {
                    File f=new File(getFilesDir(),"salesflow/secrets.json");
                    String token=new JSONObject(new String(Files.readAllBytes(f.toPath()),java.nio.charset.StandardCharsets.UTF_8)).getString("web_token");
                    if(!token.matches("[A-Za-z0-9_-]{32,100}")) throw new Exception();
                    try(Socket s=new Socket()){s.connect(new InetSocketAddress("127.0.0.1",47822),500);}
                    runOnUiThread(() -> {if(!isFinishing()) open(token);}); return;
                }catch(Exception e){try{Thread.sleep(500);}catch(InterruptedException x){return;}}
            }
            runOnUiThread(() -> showStatus("Служба не запустилась. Закройте приложение и повторите."));
        }).start();
    }
    private void showStatus(String s){TextView t=new TextView(this);t.setPadding(32,64,32,32);t.setText(s);setContentView(t);}
    private void open(String token) {
        web=new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                Uri u=r.getUrl();
                if("http".equals(u.getScheme())&&"127.0.0.1".equals(u.getHost())&&u.getPort()==47822)return false;
                if(r.isForMainFrame()&&"https".equals(u.getScheme()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(Exception ignored){}
                return true;
            }
        });
        setContentView(web);
        web.loadUrl(BASE+"/?t="+token);
    }
    @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}
