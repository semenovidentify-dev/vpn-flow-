package media.musicflow.remote;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
public class ConnectionProbeTest {
    public static void main(String[] args) throws Exception {
        String key="0123456789abcdef0123456789abcdef";
        HttpServer server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        server.createContext("/api/status",e->{
            String auth=e.getRequestHeaders().getFirst("Authorization");
            int status=("Bearer "+key).equals(auth)?200:401;
            byte[] b="{\"online\":false,\"state\":{}}".getBytes(StandardCharsets.UTF_8);
            e.getResponseHeaders().set("Content-Type","application/json; charset=utf-8");
            e.sendResponseHeaders(status,b.length);try(var out=e.getResponseBody()){out.write(b);}
        });
        server.start();
        String origin="http://127.0.0.1:"+server.getAddress().getPort();
        try{
            if(!ConnectionProbe.check(origin,key).ok)throw new AssertionError("valid key");
            var bad=ConnectionProbe.check(origin,"ffffffffffffffffffffffffffffffff");
            if(bad.ok||!bad.message.contains("401"))throw new AssertionError("wrong key");
            if(ConnectionProbe.check(origin,"bad").ok)throw new AssertionError("format");
        }finally{server.stop(0);}
        if(ConnectionProbe.check(origin,key).ok)throw new AssertionError("offline");
        System.out.println("ConnectionProbe tests passed");
    }
}
