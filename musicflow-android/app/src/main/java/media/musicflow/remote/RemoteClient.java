package media.musicflow.remote;

import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

/** No WebView, redirects, cookies, audio engine or automatic command retries. */
final class RemoteClient {
    private final String origin,key;
    private volatile HttpURLConnection active;
    private volatile boolean closed;
    RemoteClient(String origin,String key){
        this.origin=Endpoint.normalize(origin);
        if(!Endpoint.validKey(key))throw new IllegalArgumentException("Invalid pairing key");
        this.key=key;
    }
    JSONObject status() throws Exception {return request("status",null);}
    JSONObject command(String action,Object value) throws Exception {
        JSONObject body=new JSONObject().put("action",action);
        if(value!=null)body.put("value",value);
        // A POST is sent exactly once: timeout may mean that the command was delivered.
        JSONObject accepted=request("command",body);
        String id=accepted.optString("id","");
        if(id.isEmpty()||id.length()>128)throw new IOException("Mac не вернул номер команды");
        long deadline=System.nanoTime()+8_000_000_000L;
        boolean wait=true;
        while(!closed&&System.nanoTime()<deadline){
            JSONObject reply=request(wait?"status?wait="+URLEncoder.encode(id,"UTF-8"):"status",null);
            JSONObject result=reply.optJSONObject("result");
            if(result!=null&&id.equals(result.optString("id"))){
                if(!result.optBoolean("ok"))throw new IOException(result.optString("error","Команда отклонена"));
                return reply;
            }
            wait=reply.optBoolean("ack_wait",false);
            if(reply.optInt("pending",-1)==0)throw new IOException("Нет подтверждения этой команды");
            Thread.sleep(wait?40:150);
        }
        throw new IOException("Mac не подтвердил команду вовремя");
    }
    private JSONObject request(String path,JSONObject body) throws Exception {
        if(closed||Thread.currentThread().isInterrupted())throw new IOException("Подключение закрыто");
        HttpURLConnection c=(HttpURLConnection)new URL(origin+"/api/"+path).openConnection(Proxy.NO_PROXY);
        active=c;
        try{
            c.setInstanceFollowRedirects(false);c.setConnectTimeout(2500);c.setReadTimeout(3500);
            c.setUseCaches(false);c.setRequestProperty("Authorization","Bearer "+key);
            c.setRequestProperty("Accept","application/json");
            c.setRequestProperty("User-Agent","MusicFlow-Native/0.1.7");
            if(body!=null){
                c.setRequestMethod("POST");c.setDoOutput(true);
                c.setRequestProperty("Content-Type","application/json");
                byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);
                c.setFixedLengthStreamingMode(bytes.length);
                try(java.io.OutputStream out=c.getOutputStream()){out.write(bytes);}
            }
            int code=c.getResponseCode();
            if(code<200||code>=300)throw new IOException("MusicFlow HTTP "+code);
            String type=c.getContentType();
            if(type==null||!type.toLowerCase(java.util.Locale.ROOT).startsWith("application/json"))throw new IOException("Некорректный ответ MusicFlow");
            try(InputStream in=c.getInputStream()){
                ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buffer=new byte[4096];int n;
                while((n=in.read(buffer))!=-1){if(out.size()+n>262144)throw new IOException("Ответ слишком большой");out.write(buffer,0,n);}
                return new JSONObject(new String(out.toByteArray(),StandardCharsets.UTF_8));
            }
        }finally{active=null;c.disconnect();}
    }
    void close(){closed=true;HttpURLConnection c=active;if(c!=null)c.disconnect();}
}
