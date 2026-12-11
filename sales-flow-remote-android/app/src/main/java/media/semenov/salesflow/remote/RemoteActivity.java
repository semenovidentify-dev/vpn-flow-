package media.semenov.salesflow.remote;
import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.text.InputType;
import android.widget.*;
import java.net.URI;
import java.net.URL;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

public class RemoteActivity extends Activity {
    private EditText origin, token;
    private TextView status;
    private Button refresh, stop;
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setPadding(32,64,32,32);
        TextView title=new TextView(this);title.setText("Sales Flow · Mac Lab");title.setTextSize(24);l.addView(title);
        origin=new EditText(this);origin.setHint("https://имя-сервера");origin.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);origin.setSaveEnabled(false);l.addView(origin);
        token=new EditText(this);token.setHint("Отдельный токен шлюза");token.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);token.setSaveEnabled(false);l.addView(token);
        refresh=new Button(this);refresh.setText("Проверить состояние");refresh.setOnClickListener(v->request(false));l.addView(refresh);
        stop=new Button(this);stop.setText("Остановить мониторинг на Mac");stop.setEnabled(false);
        stop.setOnClickListener(v->new AlertDialog.Builder(this).setMessage("Остановить мониторинг? Уже начатые отправки могут завершиться.").setNegativeButton("Отмена",null).setPositiveButton("Остановить",(d,w)->request(true)).show());l.addView(stop);
        status=new TextView(this);status.setText("Введите адрес приватного HTTPS-шлюза и токен. Не API-ключ Telegram.");l.addView(status);
        setContentView(l);
    }
    private void request(boolean halt){
        final String base=origin.getText().toString().trim(), key=token.getText().toString().trim();
        try {
            URI u=new URI(base);
            if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||!(u.getPath().isEmpty()||"/".equals(u.getPath()))||!key.matches("[A-Za-z0-9_-]{43,100}"))throw new Exception();
        }catch(Exception e){status.setText("Нужен HTTPS-адрес без пути и действительный токен.");return;}
        refresh.setEnabled(false);stop.setEnabled(false);origin.setEnabled(false);token.setEnabled(false);status.setText("Подключаюсь…");
        new Thread(()->{
            String result; boolean running=false;
            HttpsURLConnection c=null;
            try{
                URL url=new URL(base.replaceFirst("/$","")+(halt?"/v1/stop":"/v1/status"));
                c=(HttpsURLConnection)url.openConnection(java.net.Proxy.NO_PROXY);c.setInstanceFollowRedirects(false);c.setConnectTimeout(5000);c.setReadTimeout(6000);
                c.setRequestProperty("Authorization","Bearer "+key);c.setRequestProperty("Accept","application/json");
                if(halt){c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(2);try(java.io.OutputStream out=c.getOutputStream()){out.write(new byte[]{123,125});}}
                if(c.getResponseCode()!=200)throw new Exception();
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try(InputStream in=c.getInputStream()){byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1){if(bytes.size()+n>8192)throw new Exception();bytes.write(b,0,n);}}
                JSONObject j=new JSONObject(new String(bytes.toByteArray(),StandardCharsets.UTF_8));
                running=j.getBoolean("running");
                if(halt&&running)throw new Exception();
                result=halt?"Мониторинг остановлен":("Mac: "+(running?"мониторинг включён":"мониторинг выключен")+"\nTelegram: "+j.getString("telegram")+"\nРежим: "+j.getString("mode")+"\nЗаявок сегодня: "+j.getInt("found_today")+"\nОткликов сегодня: "+j.getInt("sent_today"));
            }catch(Exception e){result="Нет подтверждения от сервера. Проверьте адрес, TLS, токен и состояние Mac.";running=false;}
            finally{if(c!=null)c.disconnect();}
            final String output=result;final boolean canStop=running;
            runOnUiThread(()->{if(isFinishing()||isDestroyed())return;status.setText(output);refresh.setEnabled(true);stop.setEnabled(canStop);origin.setEnabled(true);token.setEnabled(true);});
        },"SalesFlowRemote").start();
    }
}
