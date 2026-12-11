package media.semenov.salesflow.remote;
import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.os.SystemClock;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.text.TextWatcher;
import android.text.Editable;
import android.widget.*;
import java.net.URL;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

public class RemoteActivity extends Activity {
    private EditText origin, token;
    private TextView status;
    private Button refresh, stop, diagnostics, save, forget;
    private PairingStore store;
    private PairingTarget saved, verified;
    private boolean busy, running, corrupt;
    private long checkedAt;
    private final Handler timer=new Handler(Looper.getMainLooper());
    private static final long FRESH_MS=60000;
    private final Runnable expire=()->{invalidateStatus();updateControls();};
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        store=new PairingStore(this);
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setPadding(32,64,32,32);
        TextView title=new TextView(this);title.setText("Sales Flow · Mac Lab");title.setTextSize(24);l.addView(title);
        origin=new EditText(this);origin.setHint("https://имя-сервера");origin.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);origin.setSaveEnabled(false);origin.setSingleLine(true);l.addView(origin);
        token=new EditText(this);token.setHint("Отдельный токен шлюза");token.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);token.setSaveEnabled(false);token.setSingleLine(true);
        token.setImportantForAutofill(android.view.View.IMPORTANT_FOR_AUTOFILL_NO);l.addView(token);
        refresh=new Button(this);refresh.setText("Проверить состояние");refresh.setOnClickListener(v->request("status"));l.addView(refresh);
        save=new Button(this);save.setText("Запомнить подключение");save.setOnClickListener(v->savePairing());l.addView(save);
        forget=new Button(this);forget.setText("Забыть подключение");forget.setOnClickListener(v->new AlertDialog.Builder(this).setMessage("Удалить сохранённое подключение с телефона? Токен на Mac останется действительным.").setNegativeButton("Отмена",null).setPositiveButton("Удалить",(d,w)->forgetPairing()).show());l.addView(forget);
        stop=new Button(this);stop.setText("Остановить мониторинг на Mac");
        stop.setOnClickListener(v->new AlertDialog.Builder(this).setMessage("Остановить мониторинг на проверенном Mac? Уже начатые отправки могут завершиться.").setNegativeButton("Отмена",null).setPositiveButton("Остановить",(d,w)->request("stop")).show());l.addView(stop);
        diagnostics=new Button(this);diagnostics.setText("Диагностика задержек");diagnostics.setOnClickListener(v->request("diagnostics"));l.addView(diagnostics);
        status=new TextView(this);status.setText("Введите адрес приватного HTTPS-шлюза и токен. Не API-ключ Telegram.");l.addView(status);
        ScrollView scroll=new ScrollView(this);scroll.addView(l);setContentView(scroll);
        TextWatcher watcher=new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){invalidateStatus();updateControls();}
            public void afterTextChanged(Editable e){}
        };
        origin.addTextChangedListener(watcher);token.addTextChangedListener(watcher);
        try{
            saved=store.load();
            if(saved!=null){origin.setText(saved.origin);token.setText(saved.token);}
        }catch(Exception e){corrupt=true;status.setText("Сохранённое подключение недоступно. Удалите его и выполните сопряжение заново.");}
        updateControls();
        if(saved!=null)request("status");
    }
    private PairingTarget current() throws Exception {
        return saved!=null?saved:new PairingTarget(origin.getText().toString(),token.getText().toString());
    }
    private boolean fresh(){
        return verified!=null && SystemClock.elapsedRealtime()-checkedAt<FRESH_MS;
    }
    private void invalidateStatus(){verified=null;running=false;checkedAt=0;timer.removeCallbacks(expire);}
    private void updateControls(){
        boolean valid=!busy&&!corrupt;
        origin.setEnabled(valid&&saved==null);token.setEnabled(valid&&saved==null);
        refresh.setEnabled(valid);diagnostics.setEnabled(valid);
        stop.setEnabled(valid&&fresh()&&running);
        save.setEnabled(valid&&saved==null&&fresh());
        forget.setEnabled(!busy&&(saved!=null||corrupt));
    }
    private void savePairing(){
        if(busy||!fresh()||saved!=null)return;
        try{
            PairingTarget p=current();if(!p.same(verified))throw new IllegalStateException();
            store.save(p);saved=p;
            status.setText("Подключение сохранено с шифрованием Android Keystore.");
        }catch(Exception e){status.setText("Не удалось сохранить подключение. Повторите проверку.");}
        updateControls();
    }
    private void forgetPairing(){
        if(busy)return;
        try{store.forget();saved=null;corrupt=false;invalidateStatus();origin.setText("");token.setText("");status.setText("Подключение удалено с телефона.");}
        catch(Exception e){saved=null;corrupt=true;invalidateStatus();token.setText("");status.setText("Не удалось полностью удалить подключение. Повторите удаление.");}
        updateControls();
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
        if(busy||corrupt)return;
        final boolean halt="stop".equals(action), diag="diagnostics".equals(action);
        final PairingTarget target;
        try{target=current();}catch(Exception e){status.setText("Нужен HTTPS-адрес без пути и действительный токен.");return;}
        if(halt&&(!fresh()||!running||!target.same(verified))){
            status.setText("Сначала обновите состояние этого Mac.");updateControls();return;
        }
        busy=true;updateControls();status.setText("Подключаюсь…");
        new Thread(()->{
            String result; boolean isRunning=false, success=false;
            HttpsURLConnection c=null;
            try{
                URL url=new URL(target.origin+"/v1/"+action);
                c=(HttpsURLConnection)url.openConnection(java.net.Proxy.NO_PROXY);c.setInstanceFollowRedirects(false);c.setConnectTimeout(5000);c.setReadTimeout(6000);
                c.setRequestProperty("Authorization","Bearer "+target.token);c.setRequestProperty("Accept","application/json");
                if(halt){c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(2);try(java.io.OutputStream out=c.getOutputStream()){out.write(new byte[]{123,125});}}
                int code=c.getResponseCode();
                if(code==401)throw new SecurityException();
                if(code==503)throw new IllegalStateException("core");
                if(code!=200)throw new Exception();
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try(InputStream in=c.getInputStream()){byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1){if(bytes.size()+n>8192)throw new Exception();bytes.write(b,0,n);}}
                JSONObject j=new JSONObject(new String(bytes.toByteArray(),StandardCharsets.UTF_8));
                if(diag)result=formatDiagnostics(j);
                else {
                    if(!(j.get("running") instanceof Boolean))throw new Exception();
                    isRunning=j.getBoolean("running");
                    if(halt&&isRunning)throw new Exception();
                    result=halt?"Мониторинг остановлен":("Mac: "+(isRunning?"мониторинг включён":"мониторинг выключен")+"\nTelegram: "+j.getString("telegram")+"\nРежим: "+j.getString("mode")+"\nЗаявок сегодня: "+j.getInt("found_today")+"\nОткликов сегодня: "+j.getInt("sent_today"));
                }
                success=true;
            }catch(SecurityException e){result="Токен не принят. Проверьте сопряжение.";}
            catch(javax.net.ssl.SSLException e){result="Не удалось проверить защищённое соединение TLS.";}
            catch(IllegalStateException e){result="Серверный шлюз доступен, но ядро Mac не отвечает.";}
            catch(Exception e){result="Нет подтверждения от сервера. Проверьте сеть и состояние Mac.";}
            finally{if(c!=null)c.disconnect();}
            final String output=result;final boolean ok=success, remoteRunning=isRunning;
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed())return;
                busy=false;
                if(!ok||halt)invalidateStatus();
                else if(!diag){
                    verified=target;running=remoteRunning;checkedAt=SystemClock.elapsedRealtime();
                    timer.removeCallbacks(expire);timer.postDelayed(expire,FRESH_MS);
                }
                status.setText(output);updateControls();
            });
        },"SalesFlowRemote").start();
    }
    @Override protected void onDestroy(){timer.removeCallbacksAndMessages(null);super.onDestroy();}
}
