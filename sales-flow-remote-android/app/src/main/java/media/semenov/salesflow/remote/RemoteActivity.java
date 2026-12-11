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
    private Button refresh, stop, diagnostics;
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setPadding(32,64,32,32);
        TextView title=new TextView(this);title.setText("Sales Flow · Mac Lab");title.setTextSize(24);l.addView(title);
        origin=new EditText(this);origin.setHint("https://имя-сервера");origin.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);origin.setSaveEnabled(false);l.addView(origin);
        token=new EditText(this);token.setHint("Отдельный токен шлюза");token.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);token.setSaveEnabled(false);l.addView(token);
        refresh=new Button(this);refresh.setText("Проверить состояние");refresh.setOnClickListener(v->request("status"));l.addView(refresh);
        stop=new Button(this);stop.setText("Остановить мониторинг на Mac");stop.setEnabled(false);
        stop.setOnClickListener(v->new AlertDialog.Builder(this).setMessage("Остановить мониторинг? Уже начатые отправки могут завершиться.").setNegativeButton("Отмена",null).setPositiveButton("Остановить",(d,w)->request("stop")).show());l.addView(stop);
        diagnostics=new Button(this);diagnostics.setText("Диагностика задержек");diagnostics.setOnClickListener(v->request("diagnostics"));l.addView(diagnostics);
        status=new TextView(this);status.setText("Введите адрес приватного HTTPS-шлюза и токен. Не API-ключ Telegram.");l.addView(status);
        ScrollView scroll=new ScrollView(this);scroll.addView(l);setContentView(scroll);
    }
    private String formatDiagnostics(JSONObject j) throws Exception {
        StringBuilder out=new StringBuilder("Диагностика ядра Mac\n");
        out.append("Время работы: ").append(j.optString("uptime_s","—")).append(" с\n");
        JSONObject metrics=j.getJSONObject("latency_seconds");
        String[] keys={"publish_to_detect","analyze","notify","send_and_confirm","publish_to_confirmed"};
        String[] labels={"Публикация → обнаружение","Анализ","Уведомление","Отправка → подтверждение","Публикация → подтверждение"};
        for(int i=0;i<keys.length;i++){
            JSONObject m=metrics.getJSONObject(keys[i]);
            out.append("\n").append(labels[i]).append(": ");
            if(m.getInt("n")==0)out.append("нет данных");
            else out.append("p50 ").append(m.isNull("p50")?"—":m.getString("p50")).append(" с, p95 ").append(m.isNull("p95")?"—":m.getString("p95")).append(" с (n=").append(m.getInt("n")).append(")");
        }
        return out.toString();
    }
    private void request(String action){
        final boolean halt="stop".equals(action), diag="diagnostics".equals(action);
        final boolean wasRunning=stop.isEnabled();
        final String base=origin.getText().toString().trim(), key=token.getText().toString().trim();
        try {
            URI u=new URI(base);
            if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||!(u.getPath().isEmpty()||"/".equals(u.getPath()))||!key.matches("[A-Za-z0-9_-]{43,100}"))throw new Exception();
        }catch(Exception e){status.setText("Нужен HTTPS-адрес без пути и действительный токен.");return;}
        refresh.setEnabled(false);stop.setEnabled(false);diagnostics.setEnabled(false);origin.setEnabled(false);token.setEnabled(false);status.setText("Подключаюсь…");
        new Thread(()->{
            String result; boolean running=false;
            HttpsURLConnection c=null;
            try{
                URL url=new URL(base.replaceFirst("/$","")+("/v1/"+action));
                c=(HttpsURLConnection)url.openConnection(java.net.Proxy.NO_PROXY);c.setInstanceFollowRedirects(false);c.setConnectTimeout(5000);c.setReadTimeout(6000);
                c.setRequestProperty("Authorization","Bearer "+key);c.setRequestProperty("Accept","application/json");
                if(halt){c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(2);try(java.io.OutputStream out=c.getOutputStream()){out.write(new byte[]{123,125});}}
                if(c.getResponseCode()!=200)throw new Exception();
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try(InputStream in=c.getInputStream()){byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1){if(bytes.size()+n>8192)throw new Exception();bytes.write(b,0,n);}}
                JSONObject j=new JSONObject(new String(bytes.toByteArray(),StandardCharsets.UTF_8));
                if(diag){running=wasRunning;result=formatDiagnostics(j);}
                else {
                running=j.getBoolean("running");
                if(halt&&running)throw new Exception();
                result=halt?"Мониторинг остановлен":("Mac: "+(running?"мониторинг включён":"мониторинг выключен")+"\nTelegram: "+j.getString("telegram")+"\nРежим: "+j.getString("mode")+"\nЗаявок сегодня: "+j.getInt("found_today")+"\nОткликов сегодня: "+j.getInt("sent_today"));
                }
            }catch(Exception e){result="Нет подтверждения от сервера. Проверьте адрес, TLS, токен и состояние Mac.";running=false;}
            finally{if(c!=null)c.disconnect();}
            final String output=result;final boolean canStop=running;
            runOnUiThread(()->{if(isFinishing()||isDestroyed())return;status.setText(output);refresh.setEnabled(true);diagnostics.setEnabled(true);stop.setEnabled(canStop);origin.setEnabled(true);token.setEnabled(true);});
        },"SalesFlowRemote").start();
    }
}
