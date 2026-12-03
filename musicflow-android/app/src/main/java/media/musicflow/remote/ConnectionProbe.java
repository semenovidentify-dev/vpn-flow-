package media.musicflow.remote;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.SocketTimeoutException;
import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

final class ConnectionProbe {
    static final class Result {
        final boolean ok;
        final String message;
        Result(boolean ok,String message){this.ok=ok;this.message=message;}
    }
    static Result check(String origin,String key){
        if(!Endpoint.validKey(key))return new Result(false,"Неверный формат кода подключения");
        HttpURLConnection c=null;
        try{
            c=(HttpURLConnection)new URL(origin+"/api/status").openConnection(java.net.Proxy.NO_PROXY);
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(6000);c.setReadTimeout(6000);
            c.setRequestProperty("Authorization","Bearer "+key);
            c.setRequestProperty("Accept","application/json");
            c.setUseCaches(false);
            c.setRequestProperty("Connection","close");
            int status=c.getResponseCode();
            if(status==401)return new Result(false,"Mac отвечает, но код подключения неверный (401)");
            if(status==403)return new Result(false,"Mac отклонил адрес (403)");
            if(status!=200)return new Result(false,"Сервис ответил HTTP "+status);
            String type=c.getContentType();
            if(type==null||!type.toLowerCase(java.util.Locale.ROOT).startsWith("application/json"))
                return new Result(false,"По этому адресу отвечает не MusicFlow");
            try(InputStream in=c.getInputStream()){
                java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();
                byte[] buf=new byte[2048];int n;
                while((n=in.read(buf))!=-1){
                    if(out.size()+n>262144)return new Result(false,"Ответ сервиса слишком большой");
                    out.write(buf,0,n);
                }
                String body=new String(out.toByteArray(),StandardCharsets.UTF_8);
                if(!body.trim().startsWith("{")||!body.matches("(?s).*\\\"online\\\"\\s*:\\s*(true|false).*"))
                    return new Result(false,"Ответ не похож на MusicFlow");
            }
            return new Result(true,"Mac доступен, код принят");
        }catch(SocketTimeoutException e){return new Result(false,"Нет ответа от Mac (тайм-аут TCP/HTTP). Проверь разрешение локальной сети, VPN для MusicFlow и адрес.");}
        catch(ConnectException|NoRouteToHostException e){return new Result(false,"Нет соединения с Mac. Проверь адрес, порт и запущенный MusicFlow.");}
        catch(IOException|RuntimeException e){return new Result(false,"Не удалось соединиться с Mac ("+e.getClass().getSimpleName()+").");}
        finally{if(c!=null)c.disconnect();}
    }
}
